"""Unit tests for Phase 3 automation API routes (apps CRUD, discovery, shortcuts, workflows)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.automation.app_discovery import DiscoveredApp
from infinity.automation.browser_controller import BrowserController
from infinity.automation.file_controller import FileController
from infinity.config.settings import load_settings

pytestmark = pytest.mark.unit

TOKEN = "phase3-api-unit-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class _LiveProc:
    pid = 1234

    def wait(self, timeout: float = 0.5) -> int:
        raise subprocess.TimeoutExpired(cmd="mock", timeout=timeout)


def test_apps_shortcuts_and_workflow_crud_endpoints(tmp_path: Path) -> None:
    launched: list[list[str]] = []
    opened: list[str] = []
    notes_dir = tmp_path / "Notes"
    notes_dir.mkdir()

    browser_ctrl = BrowserController(
        popen=lambda argv, **_kw: (launched.append(argv), _LiveProc())[1],
        which=lambda name: r"C:\Mock\chrome.exe" if "chrome" in name.lower() else None,
        file_exists=lambda _p: False,
        wait_s=0.01,
    )
    file_ctrl = FileController(startfile=opened.append, home_dir=tmp_path)

    runtime = BackendRuntime(
        load_settings(),
        browser_controller=browser_ctrl,
        file_controller=file_ctrl,
        app_discoverer=lambda reg, _inc: [
            DiscoveredApp(
                name="Obsidian",
                launch_type="exe",
                target=r"C:\Apps\Obsidian.exe",
                source="start_menu",
                already_registered="obsidian" in reg,
            )
        ],
    )
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        # Discover apps
        disc = client.get("/api/v1/apps/discover", headers=AUTH)
        assert disc.status_code == 200
        assert disc.json()[0]["name"] == "Obsidian"

        # Add, conflict-check, and delete custom app
        created = client.post(
            "/api/v1/apps",
            headers=AUTH,
            json={
                "name": "Obsidian",
                "aliases": ["notes"],
                "category": "productive",
                "launch_type": "exe",
                "target": r"C:\Apps\Obsidian.exe",
            },
        )
        assert created.status_code == 200

        conflict = client.post(
            "/api/v1/apps",
            headers=AUTH,
            json={
                "name": "Duplicate",
                "aliases": ["notepad"],
                "launch_type": "exe",
                "target": "dup.exe",
            },
        )
        assert conflict.status_code == 409

        del_default = client.delete("/api/v1/apps/Notepad", headers=AUTH)
        assert del_default.status_code == 400
        assert client.delete("/api/v1/apps/Obsidian", headers=AUTH).status_code == 200
        assert client.delete("/api/v1/apps/UnknownApp", headers=AUTH).status_code == 404

        # Gmail shortcuts CRUD & open
        gmail = client.post(
            "/api/v1/shortcuts/gmail",
            headers=AUTH,
            json={
                "name": "Work Gmail",
                "aliases": ["work"],
                "browser": "chrome",
                "profile_directory": "Profile 2",
                "account_index": 2,
            },
        )
        assert gmail.status_code == 200
        gmail_id = gmail.json()["id"]

        open_gmail = client.post(f"/api/v1/shortcuts/gmail/{gmail_id}/open", headers=AUTH)
        assert open_gmail.status_code == 200
        assert open_gmail.json()["success"] is True
        assert any("mail/u/2/" in arg for cmd in launched for arg in cmd)

        # Voice/text command uses saved Gmail shortcut
        cmd_gmail = client.post("/api/v1/commands", headers=AUTH, json={"text": "open work gmail"})
        assert cmd_gmail.status_code == 200
        assert cmd_gmail.json()["success"] is True

        # Folder bookmark CRUD & open
        folder = client.post(
            "/api/v1/shortcuts/folders",
            headers=AUTH,
            json={"name": "Study Notes", "aliases": ["study"], "path": str(notes_dir)},
        )
        assert folder.status_code == 200
        folder_id = folder.json()["id"]

        open_folder = client.post(f"/api/v1/shortcuts/folders/{folder_id}/open", headers=AUTH)
        assert open_folder.status_code == 200
        assert opened[-1] == str(notes_dir)

        cmd_folder = client.post(
            "/api/v1/commands", headers=AUTH, json={"text": "open study folder"}
        )
        assert cmd_folder.status_code == 200
        assert cmd_folder.json()["success"] is True

        shortcuts = client.get("/api/v1/shortcuts", headers=AUTH).json()
        assert len(shortcuts["gmail_shortcuts"]) == 1
        assert len(shortcuts["folder_bookmarks"]) == 1

        assert client.delete(f"/api/v1/shortcuts/gmail/{gmail_id}", headers=AUTH).status_code == 200
        assert (
            client.delete(f"/api/v1/shortcuts/folders/{folder_id}", headers=AUTH).status_code == 200
        )

        # Workflow CRUD & 404 handling
        wf_body: dict[str, Any] = {
            "name": "Quick Notes",
            "aliases": ["notes flow"],
            "description": "Opens notes folder",
            "steps": [{"type": "open_folder", "path": str(notes_dir)}],
        }
        wf = client.post("/api/v1/workflows", headers=AUTH, json=wf_body)
        assert wf.status_code == 200
        wf_id = wf.json()["id"]
        assert len(client.get("/api/v1/workflows", headers=AUTH).json()) == 1
        assert client.post(f"/api/v1/workflows/{wf_id}/run", headers=AUTH).json()["success"] is True
        assert client.delete(f"/api/v1/workflows/{wf_id}", headers=AUTH).status_code == 200
        assert client.post(f"/api/v1/workflows/{wf_id}/run", headers=AUTH).status_code == 404
