"""Transactional outbox sync service coordinating SQLite, keyring, and Supabase."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel

from infinity.config.settings import Settings
from infinity.core.events import SYNC_STATUS_CHANGED, EventBus
from infinity.database.models import utc_now
from infinity.database.task_repository import TaskRepository
from infinity.productivity.task_service import TaskService
from infinity.sync.credentials import KeyringSecretStore, SecretStore
from infinity.sync.supabase_client import SupabaseAuthSession, SupabaseClient, SupabaseError

logger = logging.getLogger("infinity.sync.sync_service")

_SECRET_ACCESS = "access_token"
_SECRET_REFRESH = "refresh_token"
_STATE_USER_ID = "user_id"
_STATE_USER_EMAIL = "user_email"
_STATE_EXPIRES_AT = "session_expires_at"
_STATE_LAST_PULLED_AT = "last_pulled_at"
_STATE_LAST_SYNC_AT = "last_sync_at"

SyncStateName = Literal["disabled", "signed_out", "idle", "syncing", "offline", "error"]


class SyncStatus(BaseModel):
    """Snapshot of optional cloud sync status exposed to API and UI."""

    enabled: bool
    configured: bool
    authenticated: bool
    user_email: str | None = None
    pending_outbox: int = 0
    last_sync_at: str | None = None
    last_error: str | None = None
    state: SyncStateName = "disabled"


ClientFactory = Callable[[str, str], SupabaseClient]


class SyncService:
    """Manages optional Supabase Auth + RLS outbox push/pull synchronization."""

    def __init__(
        self,
        settings: Settings,
        repo: TaskRepository,
        task_service: TaskService,
        events: EventBus,
        *,
        secret_store: SecretStore | None = None,
        client_factory: ClientFactory | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._settings = settings
        self._repo = repo
        self._task_service = task_service
        self._events = events
        self._secrets = secret_store if secret_store is not None else KeyringSecretStore()
        self._client_factory = client_factory or (lambda url, key: SupabaseClient(url, key))
        self._last_error: str | None = None
        self._state: SyncStateName = "disabled"
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None

    def update_settings(self, settings: Settings) -> None:
        with self._lock:
            self._settings = settings
            self._publish_status()

    def is_configured(self) -> bool:
        with self._lock:
            sync_cfg = self._settings.sync
            return bool(sync_cfg.supabase_url.strip() and sync_cfg.supabase_anon_key.strip())

    def is_enabled(self) -> bool:
        with self._lock:
            return self._settings.sync.enabled and self.is_configured()

    def _build_client(self) -> SupabaseClient:
        sync_cfg = self._settings.sync
        return self._client_factory(sync_cfg.supabase_url, sync_cfg.supabase_anon_key)

    def _has_stored_session(self) -> bool:
        user_id = self._repo.get_sync_state(_STATE_USER_ID)
        if not user_id:
            return False
        return bool(self._secrets.get(_SECRET_ACCESS) or self._secrets.get(_SECRET_REFRESH))

    def status(self) -> SyncStatus:
        with self._lock:
            configured = self.is_configured()
            enabled = self._settings.sync.enabled and configured
            authenticated = configured and self._has_stored_session()
            email = self._repo.get_sync_state(_STATE_USER_EMAIL) if authenticated else None
            last_sync = self._repo.get_sync_state(_STATE_LAST_SYNC_AT)
            pending = self._repo.count_pending_outbox()

            if not enabled:
                state: SyncStateName = "disabled"
            elif not authenticated:
                state = "signed_out"
            elif self._state in {"syncing", "offline", "error"}:
                state = self._state
            else:
                state = "idle"

            return SyncStatus(
                enabled=enabled,
                configured=configured,
                authenticated=authenticated,
                user_email=email,
                pending_outbox=pending,
                last_sync_at=last_sync,
                last_error=self._last_error,
                state=state,
            )

    def sign_in(self, email: str, password: str) -> SyncStatus:
        """Authenticate against Supabase Auth, store tokens in keyring, and run initial sync."""
        with self._lock:
            if not self.is_configured():
                raise ValueError("Configure Supabase Project URL and Anon Key before signing in.")
            client = self._build_client()

        session = client.sign_in_with_password(email, password)
        with self._lock:
            self._persist_session(session)
            self._last_error = None
            self._state = "idle"
            if self._repo.get_sync_state(_STATE_LAST_PULLED_AT) is None:
                self._repo.enqueue_unsynced_backfill()
            self._publish_status()

        if self.is_enabled():
            return self.sync_now()
        return self.status()

    def sign_out(self) -> SyncStatus:
        """Clear keyring tokens and sync metadata while keeping all local tasks intact."""
        with self._lock:
            access_token = self._secrets.get(_SECRET_ACCESS)
            if access_token and self.is_configured():
                try:
                    self._build_client().sign_out(access_token)
                except Exception:
                    logger.debug("Ignoring Supabase sign-out network error.", exc_info=True)
            self._secrets.delete(_SECRET_ACCESS)
            self._secrets.delete(_SECRET_REFRESH)
            self._repo.clear_sync_state(
                _STATE_USER_ID,
                _STATE_USER_EMAIL,
                _STATE_EXPIRES_AT,
                _STATE_LAST_PULLED_AT,
                _STATE_LAST_SYNC_AT,
            )
            self._last_error = None
            self._state = "signed_out" if self.is_enabled() else "disabled"
            return self._publish_status()

    def sync_now(self) -> SyncStatus:
        """Push pending local outbox edits and pull remote updates since last cursor."""
        with self._lock:
            if not self.is_enabled():
                self._state = "disabled"
                return self._publish_status()
            if not self._has_stored_session():
                self._state = "signed_out"
                return self._publish_status()
            self._state = "syncing"
            self._last_error = None
            self._publish_status()

        try:
            client = self._build_client()
            access_token, user_id = self._ensure_valid_access_token(client)
            self._push_outbox(client, access_token, user_id)
            applied = self._pull_remote(client, access_token)

            with self._lock:
                self._repo.set_sync_state(_STATE_LAST_SYNC_AT, utc_now().isoformat())
                self._last_error = None
                self._state = "idle"
                status = self._publish_status()

            if applied > 0:
                self._task_service.notify_changed(action="synced")
            return status
        except SupabaseError as exc:
            with self._lock:
                self._last_error = str(exc)
                self._state = "offline" if exc.is_network_error else "error"
                return self._publish_status()
        except Exception as exc:
            logger.exception("Unexpected error during Supabase sync.")
            with self._lock:
                self._last_error = str(exc)
                self._state = "error"
                return self._publish_status()

    def start_scheduler(self) -> None:
        """Start optional background periodic sync loop."""
        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                return
            self._stop_event.clear()
            self._worker = threading.Thread(
                target=self._scheduler_loop,
                name="infinity-sync",
                daemon=True,
            )
            self._worker.start()

    def stop_scheduler(self) -> None:
        self._stop_event.set()
        worker = self._worker
        if worker is not None and worker.is_alive():
            worker.join(timeout=3.0)
        self._worker = None

    def _scheduler_loop(self) -> None:  # pragma: no cover
        while not self._stop_event.is_set():
            interval = max(30, self._settings.sync.auto_sync_interval_s)
            if self._stop_event.wait(interval):
                break
            if self.is_enabled() and self._has_stored_session():
                self.sync_now()

    def _persist_session(self, session: SupabaseAuthSession) -> None:
        self._secrets.set(_SECRET_ACCESS, session.access_token)
        self._secrets.set(_SECRET_REFRESH, session.refresh_token)
        self._repo.set_sync_state(_STATE_USER_ID, session.user_id)
        self._repo.set_sync_state(_STATE_USER_EMAIL, session.email)
        self._repo.set_sync_state(_STATE_EXPIRES_AT, session.expires_at.isoformat())

    def _ensure_valid_access_token(self, client: SupabaseClient) -> tuple[str, str]:
        user_id = self._repo.get_sync_state(_STATE_USER_ID)
        access_token = self._secrets.get(_SECRET_ACCESS)
        refresh_token = self._secrets.get(_SECRET_REFRESH)
        expires_raw = self._repo.get_sync_state(_STATE_EXPIRES_AT)

        if not user_id:
            raise SupabaseError("No active Supabase user session.", status_code=401)

        needs_refresh = not access_token
        if expires_raw:
            try:
                exp = datetime.fromisoformat(expires_raw)
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=UTC)
                if exp <= utc_now() + timedelta(seconds=60):
                    needs_refresh = True
            except ValueError:
                needs_refresh = True

        if not needs_refresh and access_token:
            return access_token, user_id

        if not refresh_token:
            raise SupabaseError("Supabase session expired. Please sign in again.", status_code=401)

        refreshed = client.refresh_session(refresh_token)
        self._persist_session(refreshed)
        return refreshed.access_token, refreshed.user_id

    def _push_outbox(self, client: SupabaseClient, access_token: str, user_id: str) -> None:
        due = self._repo.list_due_outbox(limit=100)
        if not due:
            return
        rows: list[dict[str, Any]] = []
        ids: list[int] = []
        for item in due:
            payload = dict(item.payload)
            payload["user_id"] = user_id
            rows.append(payload)
            ids.append(item.id)

        try:
            client.upsert_tasks(access_token, rows)
            self._repo.mark_outbox_succeeded(ids)
        except SupabaseError as exc:
            max_attempts = max((item.attempts for item in due), default=0) + 1
            backoff_s = min(15 * (2 ** min(max_attempts - 1, 7)), 1800)
            self._repo.mark_outbox_failed(
                ids,
                error=str(exc),
                next_retry_at=utc_now() + timedelta(seconds=backoff_s),
            )
            raise

    def _pull_remote(self, client: SupabaseClient, access_token: str) -> int:
        since_iso = self._repo.get_sync_state(_STATE_LAST_PULLED_AT)
        remote_rows = client.fetch_tasks_since(access_token, since_iso=since_iso)
        if not remote_rows:
            if since_iso is None:
                self._repo.set_sync_state(_STATE_LAST_PULLED_AT, utc_now().isoformat())
            return 0

        applied = self._repo.apply_remote_tasks(remote_rows)
        timestamps = [
            str(row["updated_at"])
            for row in remote_rows
            if isinstance(row.get("updated_at"), str) and row["updated_at"]
        ]
        if timestamps:
            self._repo.set_sync_state(_STATE_LAST_PULLED_AT, max(timestamps))
        return applied

    def _publish_status(self) -> SyncStatus:
        status = self.status()
        self._events.publish(SYNC_STATUS_CHANGED, status.model_dump())
        return status
