"""Unit tests for Windows foreground app resolution, UWP child PIDs, and idle math."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from infinity.monitoring import windows_monitor as wm

pytestmark = pytest.mark.unit


class FakeUser32:
    def __init__(self, pid_map: dict[int, int], title: str = "My Window") -> None:
        self._pid_map = pid_map
        self._title = title

    def GetWindowThreadProcessId(self, hwnd: int, pid_ptr: Any) -> int:  # noqa: N802
        # ctypes.byref returns a CArgObject wrapping the DWORD instance as _obj.
        target = getattr(pid_ptr, "_obj", pid_ptr)
        target.value = self._pid_map.get(hwnd, 0)
        return 1

    def EnumChildWindows(self, hwnd: int, callback: Any, _lparam: int) -> bool:  # noqa: N802
        del hwnd
        for child_hwnd in (200, 201):
            if not callback(child_hwnd, 0):
                break
        return True

    def GetWindowTextLengthW(self, _hwnd: int) -> int:  # noqa: N802
        return len(self._title)

    def GetWindowTextW(self, _hwnd: int, buf: Any, _size: int) -> int:  # noqa: N802
        buf.value = self._title
        return len(self._title)

    def GetLastInputInfo(self, info_ptr: Any) -> bool:  # noqa: N802
        target = getattr(info_ptr, "_obj", info_ptr)
        target.dwTime = 0xFFFFFF00
        return True


class FakeKernel32:
    def GetTickCount(self) -> int:  # noqa: N802
        # Simulate 32-bit tick counter wraparound past 0xFFFFFFFF.
        return 0x000012C0


def test_resolve_foreground_app_resolves_uwp_child_process() -> None:
    u32 = FakeUser32({100: 10, 200: 10, 201: 42}, title="Calculator")
    names = {10: "ApplicationFrameHost.exe", 42: "CalculatorApp.exe"}

    class FakeProcess:
        def __init__(self, pid: int) -> None:
            self._pid = pid

        def name(self) -> str:
            return names[self._pid]

    event = wm.resolve_foreground_app(
        100,
        user32=u32,
        process_cls=FakeProcess,  # type: ignore[arg-type]
        include_title=True,
    )
    assert event is not None
    assert event.executable == "calculatorapp.exe"
    assert event.display_name == "Calculator"
    assert event.is_uwp is True
    assert event.window_title == "Calculator"


def test_resolve_foreground_app_omits_title_when_disabled() -> None:
    u32 = FakeUser32({100: 11}, title="Secret Tab")

    class FakeProcess:
        def __init__(self, _pid: int) -> None:
            pass

        def name(self) -> str:
            return "Code.exe"

    event = wm.resolve_foreground_app(
        100,
        user32=u32,
        process_cls=FakeProcess,  # type: ignore[arg-type]
        include_title=False,
    )
    assert event is not None
    assert event.executable == "code.exe"
    assert event.display_name == "VS Code"
    assert event.window_title is None


def test_query_idle_seconds_handles_tick_wraparound() -> None:
    u32 = FakeUser32({})
    k32 = FakeKernel32()
    # 0x000012C0 - 0xFFFFFF00 mod 2^32 = 0x13C0 = 5056 ms -> 5 seconds.
    assert wm.query_idle_seconds(user32=u32, kernel32=k32) == 5


def test_resolve_uwp_child_pid_returns_none_when_no_child_differs() -> None:
    u32 = FakeUser32({100: 10, 200: 10, 201: 10})
    assert wm.resolve_uwp_child_pid(100, 10, user32=u32) is None
    assert isinstance(SimpleNamespace(), SimpleNamespace)
