"""Unit tests for Supabase outbox sync, offline recovery, and keyring isolation."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from infinity.config.settings import Settings, SyncSettings
from infinity.core.events import SYNC_STATUS_CHANGED, EventBus
from infinity.database.engine import DatabaseManager
from infinity.database.task_repository import TaskRepository
from infinity.productivity.task_service import TaskService
from infinity.sync.credentials import MemorySecretStore
from infinity.sync.supabase_client import SupabaseClient
from infinity.sync.sync_service import SyncService

pytestmark = pytest.mark.unit


class FakeSupabaseServer:
    """In-memory GoTrue + PostgREST test double driven via httpx.MockTransport."""

    def __init__(self) -> None:
        self.fail_rest = False
        self.rows: dict[str, dict[str, Any]] = {}
        self.push_calls = 0

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/auth/v1/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "jwt-access-1",
                    "refresh_token": "jwt-refresh-1",
                    "expires_in": 3600,
                    "user": {"id": "user-123", "email": "dev@example.com"},
                },
            )
        if path == "/auth/v1/logout":
            return httpx.Response(204)

        if path == "/rest/v1/tasks":
            if self.fail_rest:
                raise httpx.ConnectError("offline")
            if request.method == "POST":
                self.push_calls += 1
                payload = json.loads(request.content.decode("utf-8"))
                for item in payload:
                    self.rows[item["id"]] = dict(item)
                return httpx.Response(201)
            if request.method == "GET":
                since = request.url.params.get("updated_at")
                items = list(self.rows.values())
                if since and since.startswith("gt."):
                    cutoff = datetime.fromisoformat(since[3:].replace("Z", "+00:00"))
                    items = [
                        row
                        for row in items
                        if datetime.fromisoformat(str(row["updated_at"]).replace("Z", "+00:00"))
                        > cutoff
                    ]
                items.sort(key=lambda r: str(r["updated_at"]))
                return httpx.Response(200, json=items)

        return httpx.Response(404, json={"message": "Not found"})


def test_outbox_offline_recovery_and_remote_pull(tmp_path: Path) -> None:
    server = FakeSupabaseServer()
    transport = httpx.MockTransport(server.handle)
    secrets = MemorySecretStore()

    settings = Settings(
        data_dir=tmp_path / "data",
        db_file=tmp_path / "data" / "infinity.db",
        sync=SyncSettings(
            enabled=True,
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-key-test",
            auto_sync_interval_s=120,
        ),
    )

    db = DatabaseManager(settings.resolved_db_file)
    repo = TaskRepository(db)
    events = EventBus()
    sync_events: list[str] = []
    events.subscribe(
        SYNC_STATUS_CHANGED, lambda _name, payload: sync_events.append(payload["state"])
    )

    sync_holder: list[SyncService] = []
    task_service = TaskService(
        repo,
        events,
        should_enqueue_sync=lambda: bool(sync_holder and sync_holder[0].is_enabled()),
    )
    sync_service = SyncService(
        settings,
        repo,
        task_service,
        events,
        secret_store=secrets,
        client_factory=lambda url, key: SupabaseClient(url, key, transport=transport),
    )
    sync_holder.append(sync_service)

    try:
        assert sync_service.status().state == "signed_out"

        # Offline creation while sync is enabled queues into sync_outbox.
        local_task = task_service.create_task(title="Offline queued task", priority="high")
        assert repo.count_pending_outbox() == 1

        # Simulate network outage during sign-in's initial sync: auth succeeds, sync enters offline.
        server.fail_rest = True
        status_after_login = sync_service.sign_in("dev@example.com", "secret-pass")
        assert status_after_login.authenticated is True
        assert status_after_login.state == "offline"
        assert status_after_login.pending_outbox == 1
        assert secrets.get("access_token") == "jwt-access-1"

        # When connectivity returns, due outbox items (after clearing backoff) push and drain.
        server.fail_rest = False
        pending = repo.list_due_outbox(now=datetime.now(UTC) + timedelta(hours=1))
        assert len(pending) == 1
        repo.mark_outbox_failed(
            [pending[0].id],
            error="reset backoff for test",
            next_retry_at=datetime.now(UTC) - timedelta(seconds=1),
        )

        # Also stage a newer remote-created task on Supabase to verify pull convergence.
        future_ts = (datetime.now(UTC) + timedelta(seconds=10)).isoformat()
        server.rows["remote-task-1"] = {
            "id": "remote-task-1",
            "user_id": "user-123",
            "title": "Created on another device",
            "description": "Synced from cloud",
            "status": "todo",
            "priority": "medium",
            "category": "study",
            "due_at": None,
            "estimated_minutes": 30,
            "completed_at": None,
            "created_at": future_ts,
            "updated_at": future_ts,
            "deleted_at": None,
            "sync_version": 2,
        }

        recovered = sync_service.sync_now()
        assert recovered.state == "idle"
        assert recovered.pending_outbox == 0
        assert local_task.id in server.rows
        pulled = task_service.get_task("remote-task-1")
        assert pulled is not None
        assert pulled.title == "Created on another device"
        assert pulled.category == "study"

        # Remote soft-delete converges locally without resurrecting the row.
        delete_ts = (datetime.now(UTC) + timedelta(seconds=20)).isoformat()
        server.rows["remote-task-1"]["updated_at"] = delete_ts
        server.rows["remote-task-1"]["deleted_at"] = delete_ts
        sync_service.sync_now()
        assert task_service.get_task("remote-task-1") is None

        # Sign-out wipes tokens from keyring while preserving remaining local tasks.
        signed_out = sync_service.sign_out()
        assert signed_out.authenticated is False
        assert signed_out.state == "signed_out"
        assert secrets.get("access_token") is None
        assert secrets.get("refresh_token") is None
        assert task_service.get_task(local_task.id) is not None
        assert "syncing" in sync_events
    finally:
        db.dispose()
