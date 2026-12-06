"""Unit tests for AppController launch branches and verification logic."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from infinity.automation.app_controller import AppController
from infinity.automation.app_registry import AppEntry

pytestmark = pytest.mark.unit


class _FakeProc:
    def __init__(self, *, pid: int = 1234, wait_result: int | Exception = 0) -> None:
        self.pid = pid
        self._wait_result = wait_result

    def wait(self, timeout: float | None = None) -> int:
        del timeout
        if isinstance(self._wait_result, Exception):
            raise self._wait_result
        return self._wait_result


def _make_exe_entry(
    *,
    name: str = "Notepad",
    target: str = "notepad.exe",
    automation_allowed: bool = True,
    verify: str = "process",
) -> AppEntry:
    return AppEntry(
        name=name,
        launch_type="exe",
        target=target,
        automation_allowed=automation_allowed,
        verify="none" if verify == "none" else "process",
    )


def test_automation_disabled_refuses_launch() -> None:
    controller = AppController()
    res = controller.launch(_make_exe_entry(automation_allowed=False))
    assert res.success is False
    assert "disabled" in res.message


def test_exe_missing_on_path_and_absolute(tmp_path: Path) -> None:
    controller = AppController(which=lambda _: None)
    res = controller.launch(_make_exe_entry(target="missing.exe"))
    assert res.success is False
    assert "couldn't find" in res.message

    abs_missing = tmp_path / "no_such_app.exe"
    res2 = controller.launch(_make_exe_entry(target=str(abs_missing)))
    assert res2.success is False
    assert "apps.toml" in res2.message


def test_exe_timeout_running_and_clean_handoff() -> None:
    calls: list[list[str]] = []

    def fake_popen(cmd: list[str], **kwargs: Any) -> _FakeProc:
        assert "shell" not in kwargs
        calls.append(cmd)
        return _FakeProc(wait_result=subprocess.TimeoutExpired(cmd, 1.0))

    controller = AppController(popen=fake_popen, which=lambda n: f"C:\\Windows\\{n}", wait_s=0.01)
    res = controller.launch(_make_exe_entry())
    assert res.success is True
    assert res.pid == 1234
    assert calls[0][0].endswith("notepad.exe")

    controller_handoff = AppController(
        popen=lambda cmd, **kw: _FakeProc(wait_result=0),
        which=lambda n: f"C:\\Windows\\{n}",
        wait_s=0.01,
    )
    assert controller_handoff.launch(_make_exe_entry()).success is True


def test_exe_nonzero_exit_verify_branches() -> None:
    def failing_popen(cmd: list[str], **kw: Any) -> _FakeProc:
        del cmd, kw
        return _FakeProc(wait_result=1)

    # verify="none" succeeds (explorer.exe quirk)
    c_none = AppController(popen=failing_popen, which=lambda n: f"C:\\Windows\\{n}", wait_s=0.01)
    assert c_none.launch(_make_exe_entry(name="Explorer", verify="none")).success is True

    # verify="process" succeeds if process_exists is True
    c_exists = AppController(
        popen=failing_popen,
        which=lambda n: f"C:\\Windows\\{n}",
        process_exists=lambda _: True,
        wait_s=0.01,
    )
    assert c_exists.launch(_make_exe_entry()).success is True

    # verify="process" fails if process_exists is False
    c_gone = AppController(
        popen=failing_popen,
        which=lambda n: f"C:\\Windows\\{n}",
        process_exists=lambda _: False,
        wait_s=0.01,
    )
    res = c_gone.launch(_make_exe_entry())
    assert res.success is False
    assert "exited immediately" in res.message


def test_exe_oserror_uri_and_aumid() -> None:
    def raise_oserror(cmd: Any, **kw: Any) -> Any:
        del cmd, kw
        raise OSError("access denied")

    c_err = AppController(popen=raise_oserror, which=lambda n: f"C:\\{n}")
    assert c_err.launch(_make_exe_entry()).success is False

    opened_uris: list[str] = []
    c_uri = AppController(startfile=opened_uris.append)
    uri_entry = AppEntry(name="Settings", launch_type="uri", target="ms-settings:")
    assert c_uri.launch(uri_entry).success is True
    assert opened_uris == ["ms-settings:"]

    c_uri_err = AppController(startfile=lambda _: (_ for _ in ()).throw(OSError("no handler")))
    assert c_uri_err.launch(uri_entry).success is False

    aumid_cmds: list[list[str]] = []
    c_aumid = AppController(popen=lambda cmd, **kw: (aumid_cmds.append(cmd), _FakeProc())[1])
    aumid_entry = AppEntry(name="StoreApp", launch_type="aumid", target="Vendor.App!App")
    assert c_aumid.launch(aumid_entry).success is True
    assert aumid_cmds == [["explorer.exe", "shell:AppsFolder\\Vendor.App!App"]]
