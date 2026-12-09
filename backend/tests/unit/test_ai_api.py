"""API and WebSocket tests for Phase 5 Gemini status, key storage, and confirmations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infinity.ai.gemini_client import ProviderFunctionCall, ProviderTurn
from infinity.ai.schemas import AIModelInfo
from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.config.settings import load_settings
from infinity.core.tool_registry import Tool
from infinity.sync.credentials import MemorySecretStore

pytestmark = pytest.mark.unit

TOKEN = "phase5-ai-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class _FakeGeminiProvider:
    def __init__(self) -> None:
        self.turns: list[ProviderTurn] = []

    def generate_turn(
        self,
        *,
        api_key: str,
        model: str,
        system_instruction: str,
        turns: list[Any],
        tools: list[Tool],
        temperature: float,
        timeout_s: float,
    ) -> ProviderTurn:
        del api_key, model, system_instruction, turns, tools, temperature, timeout_s
        if self.turns:
            return self.turns.pop(0)
        return ProviderTurn(text="All done.")

    def health_ping(self, *, api_key: str, model: str, timeout_s: float) -> str:
        del api_key, model, timeout_s
        return "OK"

    def list_models(self, *, api_key: str, timeout_s: float) -> list[AIModelInfo]:
        del api_key, timeout_s
        return [
            AIModelInfo(id="gemini-3.6-flash", display_name="Gemini 3.6 Flash"),
            AIModelInfo(id="gemini-3.5-flash-lite", display_name="Gemini 3.5 Flash-Lite"),
        ]


def test_ai_routes_key_management_and_confirmation_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    provider = _FakeGeminiProvider()
    runtime = BackendRuntime(
        load_settings(),
        secret_store=MemorySecretStore(),
        ai_secret_store=MemorySecretStore(),
        gemini_provider=provider,
    )
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client, client.websocket_connect("/api/v1/events") as ws:
        ws.send_json({"type": "auth", "token": TOKEN})
        hello = ws.receive_json()
        assert hello["type"] == "auth.ok"
        assert hello["data"]["ai_status"]["enabled"] is False
        assert hello["data"]["ai_status"]["api_key_configured"] is False

        # Save two keys via POST /api/v1/ai/key (never returned raw in status payload).
        key1_res = client.post(
            "/api/v1/ai/key",
            headers=AUTH,
            json={"api_key": "AIzaSyFirstKey1111111", "label": "Primary"},
        )
        assert key1_res.status_code == 200
        key1_id = key1_res.json()["active_key_id"]

        key_res = client.post(
            "/api/v1/ai/key",
            headers=AUTH,
            json={"api_key": "AIzaSyFakeKey987654321", "label": "Backup"},
        )
        assert key_res.status_code == 200
        assert key_res.json()["api_key_configured"] is True
        assert len(key_res.json()["keys"]) == 2
        assert "AIzaSyFakeKey" not in key_res.text

        # Switch back to Primary and remove Backup via key pool routes.
        act_res = client.post(f"/api/v1/ai/keys/{key1_id}/activate", headers=AUTH)
        assert act_res.status_code == 200
        assert act_res.json()["active_key_id"] == key1_id

        # Test connection ping and live model listing.
        ping_res = client.post("/api/v1/ai/test", headers=AUTH)
        assert ping_res.status_code == 200
        assert ping_res.json()["success"] is True

        models_res = client.get("/api/v1/ai/models", headers=AUTH)
        assert models_res.status_code == 200
        assert [m["id"] for m in models_res.json()] == [
            "gemini-3.6-flash",
            "gemini-3.5-flash-lite",
        ]

        # Enable AI in settings.
        patch_res = client.patch(
            "/api/v1/settings",
            headers=AUTH,
            json={
                "ai": {
                    "enabled": True,
                    "privacy_notice_acknowledged": True,
                    "confirmation_mode": "destructive",
                }
            },
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["ai"]["enabled"] is True

        # Drain WS frames until settings.updated arrives.
        ws_types: list[str] = []
        for _ in range(4):
            frame = ws.receive_json()
            ws_types.append(frame["type"])
            if frame["type"] == "settings.updated":
                break
        assert "settings.updated" in ws_types

        # Create a task, then trigger an AI-proposed delete_task requiring confirmation.
        created = client.post(
            "/api/v1/tasks",
            headers=AUTH,
            json={"title": "Temp task"},
        )
        assert created.status_code == 201
        assert ws.receive_json()["type"] == "tasks.updated"

        provider.turns = [
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(name="delete_task", args={"task": "Temp task"}),
                ],
            ),
            ProviderTurn(text="Removed Temp task."),
        ]

        cmd = client.post(
            "/api/v1/commands",
            headers=AUTH,
            json={"text": "please remove my temporary task"},
        )
        assert cmd.status_code == 200
        body = cmd.json()
        assert body["intent"] == "ai_confirmation"
        conf_id = body["data"]["pending_confirmation"]["id"]

        # Confirm WS event emitted for pending approval.
        seen_types = [ws.receive_json()["type"] for _ in range(2)]
        assert "ai.confirmation_required" in seen_types

        pending_list = client.get("/api/v1/ai/confirmations", headers=AUTH)
        assert pending_list.status_code == 200
        assert len(pending_list.json()) == 1

        # Approve via REST API and confirm task was deleted.
        approve_res = client.post(
            f"/api/v1/ai/confirmations/{conf_id}/approve",
            headers=AUTH,
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["success"] is True

        tasks_after = client.get("/api/v1/tasks", headers=AUTH)
        assert tasks_after.json()["tasks"] == []

        # Delete single key then clear remaining keys.
        rem_res = client.delete(f"/api/v1/ai/keys/{key1_id}", headers=AUTH)
        assert rem_res.status_code == 200
        assert len(rem_res.json()["keys"]) == 1

        del_key = client.delete("/api/v1/ai/key", headers=AUTH)
        assert del_key.status_code == 200
        assert del_key.json()["api_key_configured"] is False
        assert del_key.json()["keys"] == []
