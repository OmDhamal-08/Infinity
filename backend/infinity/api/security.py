"""Security controls for the local Infinity API (Bearer auth, Host check, CORS)."""

from __future__ import annotations

import hmac
from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.types import ASGIApp, Receive, Scope, Send

_BEARER_SCHEME = HTTPBearer(auto_error=False)

TAURI_ORIGINS: tuple[str, ...] = (
    "http://tauri.localhost",
    "https://tauri.localhost",
    "tauri://localhost",
)

DEV_ORIGINS: tuple[str, ...] = (
    "http://localhost:1420",
    "http://127.0.0.1:1420",
)


def allowed_cors_origins(environment: str) -> list[str]:
    """Return strict CORS origins for Tauri (plus Vite dev server in development)."""
    origins = list(TAURI_ORIGINS)
    if environment == "development":
        origins.extend(DEV_ORIGINS)
    return origins


def build_allowed_hosts(port: int | None = None, *, include_testserver: bool = False) -> set[str]:
    """Build the set of allowed HTTP Host header values (DNS-rebinding mitigation)."""
    hosts: set[str] = {"127.0.0.1", "localhost"}
    if port is not None:
        hosts.add(f"127.0.0.1:{port}")
        hosts.add(f"localhost:{port}")
    if include_testserver:
        hosts.add("testserver")
    return hosts


def is_valid_token(candidate: str | None, expected: str) -> bool:
    """Compare bearer tokens in constant time."""
    if not candidate or not expected:
        return False
    return hmac.compare_digest(candidate, expected)


def make_bearer_dependency(expected_token: str) -> Callable[..., None]:
    """Create a FastAPI dependency enforcing per-launch Bearer token authentication."""

    def _require_bearer(
        credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER_SCHEME),  # noqa: B008
    ) -> None:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid Authorization header.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not is_valid_token(credentials.credentials, expected_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return _require_bearer


class HostHeaderMiddleware:
    """Pure ASGI middleware validating Host header on both HTTP and WebSocket scopes."""

    def __init__(self, app: ASGIApp, allowed_hosts: set[str]) -> None:
        self._app = app
        self._allowed = {host.lower() for host in allowed_hosts}

    def _extract_host(self, scope: Scope) -> str:
        for raw_name, raw_value in scope.get("headers", ()):
            if raw_name.lower() == b"host":
                return raw_value.decode("latin-1").strip().lower()
        return ""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type not in {"http", "websocket"}:
            await self._app(scope, receive, send)
            return

        host = self._extract_host(scope)
        if host in self._allowed:
            await self._app(scope, receive, send)
            return

        if scope_type == "websocket":
            await send({"type": "websocket.close", "code": 1008, "reason": "Invalid Host header"})
            return

        body = b'{"detail":"Invalid Host header."}'
        await send(
            {
                "type": "http.response.start",
                "status": 400,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
