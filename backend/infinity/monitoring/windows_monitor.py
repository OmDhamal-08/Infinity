"""Event-driven Windows foreground window monitor, UWP resolver, and idle detector."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import logging
import sys
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import PureWindowsPath
from typing import Any, Protocol

import psutil

from infinity.monitoring.activity_service import ActivityService, ForegroundAppEvent

logger = logging.getLogger("infinity.monitoring.windows")

EVENT_SYSTEM_FOREGROUND = 0x0003
WINEVENT_OUTOFCONTEXT = 0x0000
WINEVENT_SKIPOWNPROCESS = 0x0002
WM_QUIT = 0x0012
PM_NOREMOVE = 0x0000

_POLL_INTERVAL_S = 5.0
_SLEEP_GAP_THRESHOLD_S = 30.0

_FRIENDLY_EXE_NAMES: dict[str, str] = {
    "code.exe": "VS Code",
    "chrome.exe": "Chrome",
    "msedge.exe": "Edge",
    "brave.exe": "Brave",
    "firefox.exe": "Firefox",
    "explorer.exe": "File Explorer",
    "notepad.exe": "Notepad",
    "calculatorapp.exe": "Calculator",
    "systemsettings.exe": "Settings",
    "windowsterminal.exe": "Windows Terminal",
    "wt.exe": "Windows Terminal",
    "powershell.exe": "PowerShell",
    "pwsh.exe": "PowerShell",
    "cmd.exe": "Command Prompt",
    "spotify.exe": "Spotify",
    "discord.exe": "Discord",
    "obsidian.exe": "Obsidian",
    "notion.exe": "Notion",
}


class MonitorLifecycle(Protocol):
    """Lifecycle contract for background monitoring controllers."""

    def start(self) -> None: ...
    def stop(self) -> None: ...


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def _friendly_app_name(executable: str) -> str:
    lower = executable.strip().lower()
    if lower in _FRIENDLY_EXE_NAMES:
        return _FRIENDLY_EXE_NAMES[lower]
    stem = PureWindowsPath(executable).stem
    return stem.replace("_", " ").strip() or executable


def resolve_uwp_child_pid(
    hwnd: int,
    host_pid: int,
    *,
    user32: Any,
) -> int | None:
    """Resolve the real UWP app PID hosted inside ApplicationFrameHost.exe."""
    found_pid: list[int] = []
    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _on_child(child_hwnd: int, _lparam: int) -> bool:
        child_pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(child_hwnd, ctypes.byref(child_pid))
        if child_pid.value and child_pid.value != host_pid:
            found_pid.append(int(child_pid.value))
            return False
        return True

    callback = enum_proc_type(_on_child)
    user32.EnumChildWindows(hwnd, callback, 0)
    return found_pid[0] if found_pid else None


def resolve_foreground_app(
    hwnd: int,
    *,
    user32: Any | None = None,
    process_cls: type[psutil.Process] = psutil.Process,
    include_title: bool = False,
) -> ForegroundAppEvent | None:
    """Inspect a Win32 window handle and return normalized app metadata."""
    if not hwnd:
        return None
    u32 = user32 if user32 is not None else getattr(ctypes, "windll", None) and ctypes.windll.user32
    if u32 is None:
        return None

    pid_box = wintypes.DWORD(0)
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_box))
    pid = int(pid_box.value)
    if pid <= 0:
        return None

    try:
        proc = process_cls(pid)
        exe_name = proc.name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
        return None

    is_uwp = False
    if exe_name.lower() == "applicationframehost.exe":
        child_pid = resolve_uwp_child_pid(hwnd, pid, user32=u32)
        if child_pid is not None:
            try:
                child_proc = process_cls(child_pid)
                exe_name = child_proc.name()
                pid = child_pid
                is_uwp = True
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                pass

    window_title: str | None = None
    if include_title:
        length = int(u32.GetWindowTextLengthW(hwnd))
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            u32.GetWindowTextW(hwnd, buf, length + 1)
            window_title = buf.value.strip() or None

    return ForegroundAppEvent(
        executable=exe_name.lower(),
        display_name=_friendly_app_name(exe_name),
        window_title=window_title,
        pid=pid,
        is_uwp=is_uwp,
        observed_at=datetime.now(UTC),
    )


def query_idle_seconds(
    *,
    user32: Any | None = None,
    kernel32: Any | None = None,
) -> int:
    """Return elapsed seconds since last keyboard or mouse input via GetLastInputInfo."""
    u32 = user32 if user32 is not None else getattr(ctypes, "windll", None) and ctypes.windll.user32
    k32 = (
        kernel32
        if kernel32 is not None
        else getattr(ctypes, "windll", None) and ctypes.windll.kernel32
    )
    if u32 is None or k32 is None:
        return 0

    info = _LastInputInfo()
    info.cbSize = ctypes.sizeof(_LastInputInfo)
    if not u32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    tick_now = int(k32.GetTickCount()) & 0xFFFFFFFF
    elapsed_ms = (tick_now - int(info.dwTime)) & 0xFFFFFFFF
    return max(0, elapsed_ms // 1000)


class WindowsMonitor:
    """Runs SetWinEventHook foreground listener and GetLastInputInfo idle polling."""

    def __init__(
        self,
        activity_service: ActivityService,
        *,
        idle_threshold_s_fn: Callable[[], int],
        track_titles_fn: Callable[[], bool],
        poll_interval_s: float = _POLL_INTERVAL_S,
    ) -> None:
        self._service = activity_service
        self._idle_threshold_s_fn = idle_threshold_s_fn
        self._track_titles_fn = track_titles_fn
        self._poll_interval_s = poll_interval_s

        self._stop_event = threading.Event()
        self._hook_thread: threading.Thread | None = None
        self._idle_thread: threading.Thread | None = None
        self._hook_thread_id: int | None = None
        self._hook_ready = threading.Event()
        self._lock = threading.Lock()

    def start(self) -> None:
        if sys.platform != "win32":  # pragma: no cover
            return
        with self._lock:
            if self._hook_thread is not None and self._hook_thread.is_alive():
                return
            self._stop_event.clear()
            self._hook_ready.clear()
            self._hook_thread = threading.Thread(
                target=self._run_foreground_hook_loop,
                name="infinity-win-foreground",
                daemon=True,
            )
            self._idle_thread = threading.Thread(
                target=self._run_idle_loop,
                name="infinity-win-idle",
                daemon=True,
            )
            self._hook_thread.start()
            self._idle_thread.start()
        self._hook_ready.wait(timeout=2.0)

    def stop(self) -> None:
        self._stop_event.set()
        if sys.platform == "win32" and self._hook_thread_id is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)
            except Exception:
                logger.debug("Ignoring PostThreadMessageW error during shutdown.", exc_info=True)
        if self._hook_thread is not None and self._hook_thread.is_alive():
            self._hook_thread.join(timeout=2.0)
        if self._idle_thread is not None and self._idle_thread.is_alive():
            self._idle_thread.join(timeout=2.0)
        self._hook_thread = None
        self._idle_thread = None
        self._hook_thread_id = None

    def _emit_current_foreground(self) -> None:
        hwnd = int(ctypes.windll.user32.GetForegroundWindow())
        event = resolve_foreground_app(
            hwnd,
            include_title=self._track_titles_fn(),
        )
        if event is not None:
            self._service.on_foreground_changed(event)

    def _run_foreground_hook_loop(self) -> None:  # pragma: no cover
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._hook_thread_id = int(kernel32.GetCurrentThreadId())

        # Ensure the thread has a Win32 message queue before signaling ready.
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, PM_NOREMOVE)

        win_event_proc = ctypes.WINFUNCTYPE(
            None,
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.HWND,
            wintypes.LONG,
            wintypes.LONG,
            wintypes.DWORD,
            wintypes.DWORD,
        )

        def _callback(
            _hook: int,
            _event_id: int,
            hwnd: int,
            _id_object: int,
            _id_child: int,
            _event_thread: int,
            _event_time: int,
        ) -> None:
            if self._stop_event.is_set():
                return
            try:
                event = resolve_foreground_app(
                    hwnd,
                    user32=user32,
                    include_title=self._track_titles_fn(),
                )
                if event is not None:
                    self._service.on_foreground_changed(event)
            except Exception:
                logger.debug("Foreground hook callback error.", exc_info=True)

        # Keep callback reference alive for the lifetime of the hook.
        cb_ref = win_event_proc(_callback)
        hook = user32.SetWinEventHook(
            EVENT_SYSTEM_FOREGROUND,
            EVENT_SYSTEM_FOREGROUND,
            0,
            cb_ref,
            0,
            0,
            WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS,
        )
        self._hook_ready.set()

        if not hook:
            logger.warning("SetWinEventHook failed to register foreground hook.")
            return

        try:
            self._emit_current_foreground()
            while not self._stop_event.is_set():
                res = user32.GetMessageW(ctypes.byref(msg), 0, 0, 0)
                if res <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            user32.UnhookWinEvent(hook)
            del cb_ref

    def _run_idle_loop(self) -> None:  # pragma: no cover
        last_tick = datetime.now(UTC)
        was_idle = False
        while not self._stop_event.wait(self._poll_interval_s):
            now = datetime.now(UTC)
            wall_gap = (now - last_tick).total_seconds()
            if wall_gap > self._poll_interval_s + _SLEEP_GAP_THRESHOLD_S:
                self._service.on_sleep_gap(last_tick, now)
            last_tick = now

            try:
                idle_s = query_idle_seconds()
                threshold = max(30, self._idle_threshold_s_fn())
                is_idle = idle_s >= threshold
                if is_idle != was_idle:
                    self._service.on_idle_changed(
                        is_idle=is_idle,
                        idle_seconds=idle_s,
                        observed_at=now,
                    )
                    if was_idle and not is_idle:
                        self._emit_current_foreground()
                    was_idle = is_idle
                self._service.tick()
            except Exception:
                logger.debug("Idle monitoring poll error.", exc_info=True)
