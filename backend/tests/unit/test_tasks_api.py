"""API integration tests for tasks, sync endpoints, data export/purge, and WebSocket events."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.config.settings import load_settings
from infinity.sync.credentials import MemorySecretStore
from infinity.sync.supabase_client import SupabaseClient

pytestmark = pytest.mark.unit

TOKEN = "phase4-api-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _fake_transport(remote_rows: dict[str, dict[str, Any]]) -> httpx.MockTransport:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/v1/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "api-jwt-access",
                    "refresh_token": "api-jwt-refresh",
                    "expires_in": 3600,
                    "user": {"id": "user-api-1", "email": "api@example.com"},
                },
            )
        if request.url.path == "/auth/v1/logout":
            return httpx.Response(204)
        if request.url.path == "/rest/v1/tasks":
            if request.method == "POST":
                for row in json.loads(request.content.decode("utf-8")):
                    remote_rows[row["id"]] = row
                return httpx.Response(201)
            if request.method == "GET":
                return httpx.Response(200, json=list(remote_rows.values()))
        return httpx.Response(404)

    return httpx.MockTransport(_handler)


def test_tasks_sync_and_data_routes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    remote_rows: dict[str, dict[str, Any]] = {}
    transport = _fake_transport(remote_rows)

    runtime = BackendRuntime(
        load_settings(),
        secret_store=MemorySecretStore(),
        sync_client_factory=lambda url, key: SupabaseClient(url, key, transport=transport),
    )
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        # WebSocket initial snapshot includes tasks_summary and sync_status.
        with client.websocket_connect("/api/v1/events") as ws:
            ws.send_json({"type": "auth", "token": TOKEN})
            hello = ws.receive_json()
            assert hello["type"] == "auth.ok"
            assert hello["data"]["tasks_summary"]["total"] == 0
            assert hello["data"]["sync_status"]["state"] == "disabled"

            # Create task and observe live tasks.updated event.
            created = client.post(
                "/api/v1/tasks",
                headers=AUTH,
                json={
                    "title": "Build Phase 4 UI",
                    "priority": "high",
                    "category": "coding",
                    "estimated_minutes": 90,
                },
            )
            assert created.status_code == 201
            task_id = created.json()["id"]

            event = ws.receive_json()
            assert event["type"] == "tasks.updated"
            assert event["data"]["summary"]["total"] == 1

        # Update, complete, reopen, filter, and soft-delete.
        patched = client.patch(
            f"/api/v1/tasks/{task_id}",
            headers=AUTH,
            json={"status": "in_progress", "priority": "urgent"},
        )
        assert patched.status_code == 200
        assert patched.json()["priority"] == "urgent"

        done = client.post(f"/api/v1/tasks/{task_id}/complete", headers=AUTH)
        assert done.status_code == 200
        assert done.json()["status"] == "done"

        reopened = client.post(f"/api/v1/tasks/{task_id}/reopen", headers=AUTH)
        assert reopened.status_code == 200
        assert reopened.json()["status"] == "todo"

        listed = client.get("/api/v1/tasks?status=todo&priority=urgent", headers=AUTH)
        assert listed.status_code == 200
        assert len(listed.json()["tasks"]) == 1
        assert listed.json()["summary"]["completion_pct"] == 0.0

        # Invalid non-HTTPS Supabase URL is rejected cleanly.
        bad_url = client.patch(
            "/api/v1/settings",
            headers=AUTH,
            json={"sync": {"supabase_url": "http://insecure.example.com"}},
        )
        assert bad_url.status_code == 422

        # Configure Supabase sync, login, and push local task.
        good_cfg = client.patch(
            "/api/v1/settings",
            headers=AUTH,
            json={
                "sync": {
                    "enabled": True,
                    "supabase_url": "https://project.supabase.co",
                    "supabase_anon_key": "anon-test-key",
                    "auto_sync_interval_s": 60,
                }
            },
        )
        assert good_cfg.status_code == 200
        assert good_cfg.json()["sync"]["enabled"] is True

        login_resp = client.post(
            "/api/v1/sync/login",
            headers=AUTH,
            json={"email": "api@example.com", "password": "pw"},
        )
        assert login_resp.status_code == 200
        assert login_resp.json()["authenticated"] is True
        assert task_id in remote_rows

        logout_resp = client.post("/api/v1/sync/logout", headers=AUTH)
        assert logout_resp.status_code == 200
        assert logout_resp.json()["authenticated"] is False

        # Export local data bundle and test purge confirmation gate.
        export_resp = client.get("/api/v1/data/export", headers=AUTH)
        assert export_resp.status_code == 200
        assert len(export_resp.json()["tasks"]) == 1

        unconfirmed = client.post(
            "/api/v1/data/purge-tasks",
            headers=AUTH,
            json={"confirm": False},
        )
        assert unconfirmed.status_code == 400

        confirmed = client.post(
            "/api/v1/data/purge-tasks",
            headers=AUTH,
            json={"confirm": True},
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["deleted_count"] == 1
        assert confirmed.json()["summary"]["total"] == 0

        missing_del = client.delete(f"/api/v1/tasks/{task_id}", headers=AUTH)
        assert missing_del.status_code == 404

        # Create, filter, and toggle daily recurring task via API.
        daily_resp = client.post(
            "/api/v1/tasks",
            headers=AUTH,
            json={"title": "Daily standup prep", "recurrence": "daily"},
        )
        assert daily_resp.status_code == 201
        daily_data = daily_resp.json()
        assert daily_data["recurrence"] == "daily"
        assert daily_data["recurrence_date"] is not None

        daily_list = client.get("/api/v1/tasks?recurrence=daily", headers=AUTH)
        assert daily_list.status_code == 200
        assert [t["id"] for t in daily_list.json()["tasks"]] == [daily_data["id"]]

        cleared = client.patch(
            f"/api/v1/tasks/{daily_data['id']}",
            headers=AUTH,
            json={"recurrence": "none"},
        )
        assert cleared.status_code == 200
        assert cleared.json()["recurrence"] == "none"
        assert cleared.json()["recurrence_date"] is None
