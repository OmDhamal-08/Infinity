"""Unit tests for Chrome/Edge profile discovery, URL validation, and Gmail launching."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from infinity.automation.browser_controller import (
    BrowserController,
    build_gmail_url,
    discover_browser_profiles,
    validate_http_url,
)

pytestmark = pytest.mark.unit


class _FakeProc:
    def __init__(self, pid: int = 4242, *, stay_alive: bool = True, exit_code: int = 0) -> None:
        self.pid = pid
        self._stay_alive = stay_alive
        self._exit_code = exit_code

    def wait(self, timeout: float = 0.8) -> int:
        del timeout
        if self._stay_alive:
            raise subprocess.TimeoutExpired(cmd="chrome.exe", timeout=0.8)
        return self._exit_code


def test_url_and_gmail_validation() -> None:
    assert validate_http_url("leetcode.com") == "https://leetcode.com"
    assert validate_http_url("https://github.com/test") == "https://github.com/test"
    assert build_gmail_url(2) == "https://mail.google.com/mail/u/2/"

    with pytest.raises(ValueError, match="http/https"):
        validate_http_url("javascript:alert(1)")
    with pytest.raises(ValueError, match="http/https"):
        validate_http_url("file:///C:/Windows/System32/cmd.exe")
    with pytest.raises(ValueError, match="between 0 and 20"):
        build_gmail_url(99)


def test_discover_browser_profiles_reads_local_state(tmp_path: Path) -> None:
    chrome_state = tmp_path / "Google" / "Chrome" / "User Data" / "Local State"
    chrome_state.parent.mkdir(parents=True)
    chrome_state.write_text(
        json.dumps(
            {
                "profile": {
                    "info_cache": {
                        "Default": {"name": "Personal", "user_name": "me@example.com"},
                        "Profile 1": {"name": "College", "user_name": "college@edu.in"},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    profiles = discover_browser_profiles(tmp_path)
    assert len(profiles) == 2
    assert profiles[0].browser == "chrome"
    assert profiles[0].directory == "Default"
    assert profiles[0].display_name == "Personal"
    assert profiles[1].directory == "Profile 1"
    assert profiles[1].email == "college@edu.in"


def test_browser_controller_launches_profile_and_gmail_without_shell() -> None:
    calls: list[list[str]] = []

    def fake_popen(argv: list[str], **kwargs: Any) -> _FakeProc:
        assert kwargs.get("shell") is None
        calls.append(argv)
        return _FakeProc()

    ctrl = BrowserController(
        popen=fake_popen,
        which=lambda name: r"C:\Chrome\chrome.exe" if "chrome" in name.lower() else None,
        file_exists=lambda _p: False,
        wait_s=0.01,
    )

    res = ctrl.open_profile(
        "chrome",
        profile_directory="Profile 1",
        urls=["leetcode.com", "https://github.com"],
    )
    assert res.success is True
    assert calls[-1] == [
        r"C:\Chrome\chrome.exe",
        "--profile-directory=Profile 1",
        "https://leetcode.com",
        "https://github.com",
    ]

    gmail_res = ctrl.open_gmail(account_index=1, browser="chrome", profile_directory="Profile 1")
    assert gmail_res.success is True
    assert "https://mail.google.com/mail/u/1/" in calls[-1]

    bad_url = ctrl.open_profile("chrome", urls=["file:///etc/passwd"])
    assert bad_url.success is False
    assert "http/https" in bad_url.message
