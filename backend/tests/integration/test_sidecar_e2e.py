"""Process-level end-to-end smoke test for the Infinity local FastAPI sidecar."""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from websockets.sync.client import connect as ws_connect

pytestmark = pytest.mark.integration


def test_sidecar_process_lifecycle_auth_and_websocket(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    env = os.environ.copy()
    env["APPDATA"] = str(tmp_path / "roaming")
    env["LOCALAPPDATA"] = str(tmp_path / "local")
    env["INFINITY_CONFIG_FILE"] = str(tmp_path / "roaming" / "Infinity" / "config.toml")

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "infinity",
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--token-stdin",
            "--no-console-log",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )

    try:
        assert proc.stdin is not None
        assert proc.stdout is not None
        proc.stdin.write(f"{token}\n")
        proc.stdin.flush()
        proc.stdin.close()

        ready_payload: dict[str, object] | None = None
        for _ in range(50):
            line = proc.stdout.readline()
            if not line:
                break
            if line.startswith("INFINITY_READY "):
                ready_payload = json.loads(line.removeprefix("INFINITY_READY ").strip())
                break

        assert ready_payload is not None, f"Sidecar did not emit INFINITY_READY: {proc.poll()}"
        host = str(ready_payload["host"])
        port = int(str(ready_payload["port"]))
        assert host == "127.0.0.1"
        assert port > 0

        base_url = f"http://{host}:{port}"
        headers = {"Authorization": f"Bearer {token}"}

        with httpx.Client(base_url=base_url, timeout=5.0, trust_env=False) as client:
            # Unauthenticated blocked
            unauth = client.get("/api/v1/health")
            assert unauth.status_code == 401, unauth.text

            # DNS-rebinding Host header blocked
            spoofed = client.get(
                "/api/v1/health",
                headers={**headers, "Host": "evil.example"},
            )
            assert spoofed.status_code == 400

            # Authenticated health + command work
            health = client.get("/api/v1/health", headers=headers)
            assert health.status_code == 200
            assert health.json()["voice_state"] == "standby"

            cmd = client.post(
                "/api/v1/commands",
                headers=headers,
                json={"text": "what time is it"},
            )
            assert cmd.status_code == 200
            assert cmd.json()["intent"] == "get_time"

            # WebSocket authenticates and receives live command response event
            with ws_connect(
                f"ws://{host}:{port}/api/v1/events",
                open_timeout=5,
                proxy=None,
            ) as ws:
                ws.send(json.dumps({"type": "auth", "token": token}))
                auth_reply = json.loads(str(ws.recv(timeout=5)))
                assert auth_reply["type"] == "auth.ok"

                # Trigger another command and confirm live WS push
                cmd2 = client.post(
                    "/api/v1/commands",
                    headers=headers,
                    json={"text": "what is today's date"},
                )
                assert cmd2.status_code == 200

                received_types: set[str] = set()
                for _ in range(5):
                    msg = json.loads(str(ws.recv(timeout=5)))
                    received_types.add(str(msg["type"]))
                    if "voice.response" in received_types:
                        break
                assert "voice.response" in received_types

            # Clean shutdown exits 0
            shutdown = client.post("/api/v1/shutdown", headers=headers)
            assert shutdown.status_code == 200

        exit_code = proc.wait(timeout=10)
        assert exit_code == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
