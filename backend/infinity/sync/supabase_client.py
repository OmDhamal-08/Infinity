"""Lightweight httpx client for Supabase GoTrue Auth and PostgREST endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel


class SupabaseError(Exception):
    """Raised when a Supabase Auth or REST request fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        is_network_error: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.is_network_error = is_network_error


class SupabaseAuthSession(BaseModel):
    """Authenticated Supabase user session."""

    access_token: str
    refresh_token: str
    user_id: str
    email: str
    expires_at: datetime


def validate_supabase_url(raw_url: str) -> str:
    """Validate Supabase project URL scheme and host."""
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        raise ValueError("Supabase URL must not be empty.")
    parsed = urlparse(cleaned)
    is_local = parsed.hostname in {"127.0.0.1", "localhost"}
    if parsed.scheme != "https" and not (parsed.scheme == "http" and is_local):
        raise ValueError("Supabase URL must use https:// (or http://localhost for local testing).")
    if not parsed.netloc:
        raise ValueError("Supabase URL is missing a valid host.")
    return cleaned


class SupabaseClient:
    """Typed REST + Auth client for Supabase without heavy SDK transitive dependencies."""

    def __init__(
        self,
        base_url: str,
        anon_key: str,
        *,
        timeout_s: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = validate_supabase_url(base_url)
        clean_key = anon_key.strip()
        if not clean_key:
            raise ValueError("Supabase anon key must not be empty.")
        self._anon_key = clean_key
        self._timeout_s = timeout_s
        self._transport = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._base_url,
            timeout=self._timeout_s,
            transport=self._transport,
            trust_env=False,
        )

    def _base_headers(self, access_token: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self._anon_key,
            "Content-Type": "application/json",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        else:
            headers["Authorization"] = f"Bearer {self._anon_key}"
        return headers

    @staticmethod
    def _extract_error(response: httpx.Response) -> str:
        try:
            body = response.json()
        except ValueError:
            return response.text.strip() or f"HTTP {response.status_code}"
        if isinstance(body, dict):
            for key in ("error_description", "msg", "message", "error"):
                val = body.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
        return f"HTTP {response.status_code}"

    def _parse_session(self, data: dict[str, Any]) -> SupabaseAuthSession:
        access = str(data.get("access_token") or "").strip()
        refresh = str(data.get("refresh_token") or "").strip()
        raw_user = data.get("user")
        user: dict[str, Any] = raw_user if isinstance(raw_user, dict) else {}
        user_id = str(user.get("id") or "").strip()
        email = str(user.get("email") or "").strip()
        expires_in = int(data.get("expires_in") or 3600)
        if not access or not refresh or not user_id:
            raise SupabaseError("Incomplete session payload returned by Supabase Auth.")
        return SupabaseAuthSession(
            access_token=access,
            refresh_token=refresh,
            user_id=user_id,
            email=email,
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_in),
        )

    def sign_in_with_password(self, email: str, password: str) -> SupabaseAuthSession:
        try:
            with self._client() as client:
                resp = client.post(
                    "/auth/v1/token",
                    params={"grant_type": "password"},
                    headers=self._base_headers(),
                    json={"email": email.strip(), "password": password},
                )
        except httpx.HTTPError as exc:
            raise SupabaseError(
                f"Network error contacting Supabase Auth: {exc}",
                is_network_error=True,
            ) from exc

        if resp.status_code >= 400:
            raise SupabaseError(self._extract_error(resp), status_code=resp.status_code)
        return self._parse_session(resp.json())

    def refresh_session(self, refresh_token: str) -> SupabaseAuthSession:
        try:
            with self._client() as client:
                resp = client.post(
                    "/auth/v1/token",
                    params={"grant_type": "refresh_token"},
                    headers=self._base_headers(),
                    json={"refresh_token": refresh_token},
                )
        except httpx.HTTPError as exc:
            raise SupabaseError(
                f"Network error refreshing Supabase session: {exc}",
                is_network_error=True,
            ) from exc

        if resp.status_code >= 400:
            raise SupabaseError(self._extract_error(resp), status_code=resp.status_code)
        return self._parse_session(resp.json())

    def sign_out(self, access_token: str) -> None:
        try:
            with self._client() as client:
                client.post(
                    "/auth/v1/logout",
                    headers=self._base_headers(access_token),
                )
        except httpx.HTTPError:
            # Local sign-out still succeeds even if offline.
            return

    def upsert_tasks(self, access_token: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        headers = {
            **self._base_headers(access_token),
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }
        try:
            with self._client() as client:
                resp = client.post(
                    "/rest/v1/tasks",
                    params={"on_conflict": "id"},
                    headers=headers,
                    json=rows,
                )
        except httpx.HTTPError as exc:
            raise SupabaseError(
                f"Network error pushing tasks: {exc}",
                is_network_error=True,
            ) from exc

        if resp.status_code >= 400:
            raise SupabaseError(self._extract_error(resp), status_code=resp.status_code)

    def fetch_tasks_since(
        self,
        access_token: str,
        since_iso: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {
            "select": "*",
            "order": "updated_at.asc",
        }
        if since_iso:
            params["updated_at"] = f"gt.{since_iso}"

        try:
            with self._client() as client:
                resp = client.get(
                    "/rest/v1/tasks",
                    params=params,
                    headers=self._base_headers(access_token),
                )
        except httpx.HTTPError as exc:
            raise SupabaseError(
                f"Network error fetching tasks: {exc}",
                is_network_error=True,
            ) from exc

        if resp.status_code >= 400:
            raise SupabaseError(self._extract_error(resp), status_code=resp.status_code)
        data = resp.json()
        return data if isinstance(data, list) else []
