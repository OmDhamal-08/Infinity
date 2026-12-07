"""Unit tests for TargetResolver, dynamic Chrome profile names, and Website Bookmarks."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.security import build_allowed_hosts
from infinity.automation.app_registry import AppEntry
from infinity.automation.app_store import AppStore
from infinity.automation.automation_store import AutomationStore
from infinity.automation.browser_controller import (
    BrowserController,
    BrowserProfile,
    resolve_browser_profile,
)
from infinity.automation.file_controller import FileController
from infinity.automation.target_resolver import TargetResolver
from infinity.automation.workflow_engine import WorkflowStore
from infinity.config.settings import load_settings

pytestmark = pytest.mark.unit

TOKEN = "smart-resolver-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class _LiveProc:
    pid = 7777

    def wait(self, timeout: float = 0.5) -> int:
        raise subprocess.TimeoutExpired(cmd="mock", timeout=timeout)


def test_dynamic_profile_resolution_reflects_live_renames() -> None:
    live_profiles = [
        BrowserProfile(
            browser="chrome",
            directory="Default",
            display_name="Personal",
            email="personal@gmail.com",
        ),
        BrowserProfile(
            browser="chrome",
            directory="Profile 3",
            display_name="Professional Email",
            email="work@company.com",
        ),
    ]

    hit_prof = resolve_browser_profile("professional", live_profiles)
    assert hit_prof is not None
    assert hit_prof.directory == "Profile 3"

    hit_personal = resolve_browser_profile("personal email", live_profiles)
    assert hit_personal is not None
    assert hit_personal.directory == "Default"

    # Simulate user renaming Chrome profile from "Personal" -> "College" directly in Chrome.
    live_profiles[0] = BrowserProfile(
        browser="chrome",
        directory="Default",
        display_name="College",
        email="personal@gmail.com",
    )
    renamed_hit = resolve_browser_profile("college email", live_profiles)
    assert renamed_hit is not None
    assert renamed_hit.directory == "Default"


def test_unified_resolver_handles_folders_profiles_websites_and_ambiguity(tmp_path: Path) -> None:
    app_store = AppStore(tmp_path / "apps.toml")
    auto_store = AutomationStore(tmp_path / "automation.toml")
    wf_store = WorkflowStore(tmp_path / "workflows.toml")

    completed_dir = tmp_path / "Completed Projects"
    completed_dir.mkdir()
    auto_store.upsert_folder_bookmark(name="Completed Projects", path=str(completed_dir))
    auto_store.upsert_website_bookmark(
        name="LeetCode",
        url="leetcode.com/problemset",
        browser="chrome",
        profile_directory="Profile 3",
    )

    profiles = [
        BrowserProfile(
            browser="chrome",
            directory="Default",
            display_name="Personal",
            email="me@gmail.com",
        ),
        BrowserProfile(
            browser="chrome",
            directory="Profile 3",
            display_name="Professional Email",
            email="pro@gmail.com",
        ),
    ]

    resolver = TargetResolver(
        app_store=app_store,
        automation_store=auto_store,
        workflow_store=wf_store,
        profile_discoverer=lambda: profiles,
        home_dir=tmp_path,
    )

    # Singular voice phrasing matches plural folder bookmark without saying "folder"!
    folder_res = resolver.resolve("completed project")
    assert folder_res.status == "matched"
    assert folder_res.target is not None
    assert folder_res.target.kind == "folder"
    assert folder_res.target.tool_name == "open_folder"

    # Website bookmark resolves without saying "website"
    site_res = resolver.resolve("leetcode")
    assert site_res.status == "matched"
    assert site_res.target is not None
    assert site_res.target.kind == "website"
    assert site_res.target.tool_params["url"] == "https://leetcode.com/problemset"
    assert site_res.target.tool_params["profile_directory"] == "Profile 3"

    # Chrome profile named "Professional Email" implies opening Gmail automatically!
    pro_res = resolver.resolve("professional")
    assert pro_res.status == "matched"
    assert pro_res.target is not None
    assert pro_res.target.kind == "gmail"
    assert pro_res.target.tool_params["profile_directory"] == "Profile 3"

    # Chrome profile named "Personal" opens Chrome profile directly unless email requested
    pers_res = resolver.resolve("personal")
    assert pers_res.status == "matched"
    assert pers_res.target is not None
    assert pers_res.target.kind == "browser_profile"
    assert pers_res.target.tool_params["profile_directory"] == "Default"

    # Ambiguity check: app + folder sharing exact same name asks for clarification
    docker_dir = tmp_path / "Docker"
    docker_dir.mkdir()
    app_store.upsert_app(
        AppEntry(name="Docker", aliases=["docker"], launch_type="exe", target="docker.exe")
    )
    auto_store.upsert_folder_bookmark(name="Docker", path=str(docker_dir))

    amb = resolver.resolve("docker")
    assert amb.status == "ambiguous"
    assert "app" in amb.message
    assert "folder" in amb.message

    explicit = resolver.resolve("docker", hint="folder")
    assert explicit.status == "matched"
    assert explicit.target is not None
    assert explicit.target.kind == "folder"


def test_end_to_end_smart_commands_and_website_bookmarks_api(tmp_path: Path) -> None:
    launched: list[list[str]] = []
    opened_paths: list[str] = []

    completed_dir = tmp_path / "Completed Projects"
    completed_dir.mkdir()

    live_profiles = [
        BrowserProfile(
            browser="chrome",
            directory="Default",
            display_name="Personal",
            email="me@gmail.com",
        ),
        BrowserProfile(
            browser="chrome",
            directory="Profile 3",
            display_name="Professional Email",
            email="pro@gmail.com",
        ),
    ]

    browser_ctrl = BrowserController(
        popen=lambda argv, **_kw: (launched.append(argv), _LiveProc())[1],
        which=lambda name: r"C:\Mock\chrome.exe" if "chrome" in name.lower() else None,
        file_exists=lambda _p: False,
        wait_s=0.01,
    )
    file_ctrl = FileController(startfile=opened_paths.append, home_dir=tmp_path)

    runtime = BackendRuntime(
        load_settings(),
        browser_controller=browser_ctrl,
        file_controller=file_ctrl,
        profile_discoverer=lambda: list(live_profiles),
    )
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        # Save Completed Projects folder bookmark
        client.post(
            "/api/v1/shortcuts/folders",
            headers=AUTH,
            json={"name": "Completed Projects", "path": str(completed_dir)},
        )

        # Plain "open completed project" now opens the folder directly!
        r1 = client.post("/api/v1/commands", headers=AUTH, json={"text": "open completed project"})
        assert r1.status_code == 200
        assert r1.json()["success"] is True
        assert r1.json()["intent"] == "open_folder"
        assert opened_paths[-1] == str(completed_dir)

        # "open personal email" matches live Personal profile and opens Gmail!
        r2 = client.post("/api/v1/commands", headers=AUTH, json={"text": "open personal email"})
        assert r2.status_code == 200
        assert r2.json()["success"] is True
        assert "--profile-directory=Default" in launched[-1]
        assert "https://mail.google.com/mail/u/0/" in launched[-1]

        # "open professional" matches live "Professional Email" profile and opens Gmail!
        r3 = client.post("/api/v1/commands", headers=AUTH, json={"text": "open professional"})
        assert r3.status_code == 200
        assert r3.json()["success"] is True
        assert "--profile-directory=Profile 3" in launched[-1]
        assert "https://mail.google.com/mail/u/0/" in launched[-1]

        # Direct profile open API
        r4 = client.post(
            "/api/v1/browsers/profiles/open",
            headers=AUTH,
            json={"browser": "chrome", "profile_directory": "Default", "open_gmail": False},
        )
        assert r4.status_code == 200
        assert r4.json()["success"] is True

        # Website bookmark CRUD + open via command
        site = client.post(
            "/api/v1/shortcuts/websites",
            headers=AUTH,
            json={
                "name": "GitHub",
                "aliases": ["my github"],
                "url": "github.com",
                "browser": "chrome",
                "profile_directory": "Profile 3",
            },
        )
        assert site.status_code == 200
        site_id = site.json()["id"]

        r5 = client.post("/api/v1/commands", headers=AUTH, json={"text": "open github"})
        assert r5.status_code == 200
        assert r5.json()["success"] is True
        assert "https://github.com" in launched[-1]

        assert (
            client.post(f"/api/v1/shortcuts/websites/{site_id}/open", headers=AUTH).status_code
            == 200
        )
        assert (
            client.delete(f"/api/v1/shortcuts/websites/{site_id}", headers=AUTH).status_code == 200
        )
