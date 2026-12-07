"""Unit tests for authenticated WebSocket event streaming."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.config.settings import load_settings
from infinity.core.events import VOICE_WAKE_DETECTED

pytestmark = pytest.mark.unit

TOKEN = "ws-test-token"


def _make_app() -> tuple[BackendRuntime, TestClient]:
    runtime = BackendRuntime(load_settings())
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))
    return runtime, TestClient(app)


def test_ws_rejects_invalid_token() -> None:
    _, client = _make_app()
    with client, client.websocket_connect("/api/v1/events") as ws:
        ws.send_json({"type": "auth", "token": "wrong-token"})
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_json()
        assert exc_info.value.code == 4401


def test_ws_authenticates_pings_and_streams_events() -> None:
    runtime, client = _make_app()
    with client, client.websocket_connect("/api/v1/events") as ws:
        ws.send_json({"type": "auth", "token": TOKEN})
        auth_ok = ws.receive_json()
        assert auth_ok["type"] == "auth.ok"
        assert auth_ok["data"]["voice"]["state"] == "standby"

        ws.send_json({"type": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"

        runtime.events.publish(VOICE_WAKE_DETECTED, {"source": "unit-test"})
        pushed = ws.receive_json()
        assert pushed["type"] == VOICE_WAKE_DETECTED
        assert pushed["data"]["source"] == "unit-test"
