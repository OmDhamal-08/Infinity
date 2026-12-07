"""End-to-end integration test verifying Phase 3 Placement Workspace workflow & API."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.automation.app_controller import AppController
from infinity.automation.browser_controller import BrowserController, BrowserProfile
from infinity.automation.file_controller import FileController
from infinity.config.settings import load_settings

pytestmark = pytest.mark.integration

TOKEN = "phase3-placement-e2e-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class _LiveProc:
    pid = 9001

    def wait(self, timeout: float = 1.0) -> int:
        raise subprocess.TimeoutExpired(cmd="stub", timeout=timeout)


def test_saved_placement_workspace_workflow_executes_and_verifies_all_steps(
    tmp_path: Path,
) -> None:
    launched_cmds: list[list[str]] = []
    opened_paths: list[str] = []

    docs = tmp_path / "Documents"
    docs.mkdir()

    def fake_popen(argv: list[str], **_kwargs: Any) -> _LiveProc:
        launched_cmds.append(argv)
        return _LiveProc()

    app_ctrl = AppController(
        popen=fake_popen,
        which=lambda name: f"C:\\Mock\\{name}",
        wait_s=0.01,
    )
    browser_ctrl = BrowserController(
        popen=fake_popen,
        which=lambda name: r"C:\Mock\chrome.exe" if "chrome" in name.lower() else None,
        wait_s=0.01,
    )
    file_ctrl = FileController(startfile=opened_paths.append, home_dir=tmp_path)

    runtime = BackendRuntime(
        load_settings(),
        app_controller=app_ctrl,
        browser_controller=browser_ctrl,
        file_controller=file_ctrl,
        profile_discoverer=lambda: [
            BrowserProfile(
                browser="chrome",
                directory="Profile 1",
                display_name="Placement",
                email="dev@college.edu",
            )
        ],
    )
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        # Override VS Code to a resolvable mock executable via Phase 3 Apps API
        upsert_app = client.post(
            "/api/v1/apps",
            headers=AUTH,
            json={
                "name": "VS Code",
                "aliases": ["vscode", "code"],
                "category": "productive",
                "launch_type": "exe",
                "target": "code.exe",
            },
        )
        assert upsert_app.status_code == 200
        assert upsert_app.json()["is_override"] is True

        # Browser profiles discovered
        profiles = client.get("/api/v1/browsers/profiles", headers=AUTH)
        assert profiles.status_code == 200
        assert profiles.json()[0]["directory"] == "Profile 1"

        # Save Placement Workspace template workflow
        tpl = client.post(
            "/api/v1/workflows/templates/placement",
            headers=AUTH,
            json={
                "profile_directory": "Profile 1",
                "gmail_account_index": 1,
                "workspace_folder": "Documents",
            },
        )
        assert tpl.status_code == 200
        wf_id = tpl.json()["id"]

        # Connect WebSocket, run Placement Workspace workflow, verify live step events + all steps
        with client.websocket_connect("/api/v1/events") as ws:
            ws.send_json({"type": "auth", "token": TOKEN})
            assert ws.receive_json()["type"] == "auth.ok"

            run_resp = client.post(f"/api/v1/workflows/{wf_id}/run", headers=AUTH)
            assert run_resp.status_code == 200
            result = run_resp.json()
            assert result["success"] is True
            assert result["total_steps"] == 4
            assert result["passed_steps"] == 4
            assert all(step["verified"] is True for step in result["steps"])

            # Verify actual launched commands and folder open
            assert any("code.exe" in cmd[0] for cmd in launched_cmds)
            assert any("--profile-directory=Profile 1" in cmd for cmd in launched_cmds)
            assert any("https://mail.google.com/mail/u/1/" in cmd for cmd in launched_cmds)
            assert opened_paths == [str(docs)]

            # Verify workflow can also be triggered via natural text/voice command
            cmd_resp = client.post(
                "/api/v1/commands",
                headers=AUTH,
                json={"text": "Hey Infinity, start placement workspace"},
            )
            assert cmd_resp.status_code == 200
            assert cmd_resp.json()["intent"] == "run_workflow"
            assert cmd_resp.json()["success"] is True
