"""Safe, verified Windows application launcher (exe, URI, AUMID; never shell=True)."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psutil

from infinity.automation.app_registry import AppEntry

logger = logging.getLogger("infinity.automation.app_controller")

_DETACHED_FLAGS: int = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
)


@dataclass(frozen=True)
class LaunchResult:
    """Outcome of attempting to launch a registered Windows application."""

    success: bool
    message: str
    pid: int | None = None


def _default_process_exists(exe_name: str) -> bool:
    target = exe_name.lower()
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info.get("name")
            if isinstance(name, str) and name.lower() == target:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


def _default_startfile(target: str) -> None:  # pragma: no cover
    os.startfile(target)  # type: ignore[attr-defined]


class AppController:
    """Launches registered applications without shell interpolation and verifies startup."""

    def __init__(
        self,
        *,
        popen: Callable[..., Any] = subprocess.Popen,
        startfile: Callable[[str], None] = _default_startfile,
        which: Callable[[str], str | None] = shutil.which,
        process_exists: Callable[[str], bool] = _default_process_exists,
        wait_s: float = 1.0,
    ) -> None:
        self._popen = popen
        self._startfile = startfile
        self._which = which
        self._process_exists = process_exists
        self._wait_s = wait_s

    def launch(self, entry: AppEntry) -> LaunchResult:
        """Launch an AppEntry according to its launch_type and verify execution."""
        if not entry.automation_allowed:
            return LaunchResult(
                success=False,
                message=f"Automation is disabled for {entry.name}.",
            )

        if entry.launch_type == "uri":
            return self._launch_uri(entry)
        if entry.launch_type == "aumid":
            return self._launch_aumid(entry)
        return self._launch_exe(entry)

    def _launch_uri(self, entry: AppEntry) -> LaunchResult:
        try:
            self._startfile(entry.target)
        except OSError as exc:
            logger.warning("Failed to open URI for %s: %s", entry.name, exc)
            return LaunchResult(success=False, message=f"Couldn't open {entry.name}: {exc}")
        return LaunchResult(success=True, message=f"Opened {entry.name}.")

    def _launch_aumid(self, entry: AppEntry) -> LaunchResult:
        try:
            proc = self._popen(
                ["explorer.exe", f"shell:AppsFolder\\{entry.target}"],
                close_fds=True,
                creationflags=_DETACHED_FLAGS,
            )
        except OSError as exc:
            logger.warning("Failed to launch AUMID %s: %s", entry.name, exc)
            return LaunchResult(success=False, message=f"Couldn't open {entry.name}: {exc}")
        return LaunchResult(
            success=True,
            message=f"Opened {entry.name}.",
            pid=getattr(proc, "pid", None),
        )

    def _launch_exe(self, entry: AppEntry) -> LaunchResult:
        expanded = os.path.expandvars(entry.target)
        candidate = Path(expanded)

        if candidate.is_absolute():
            if not candidate.exists():
                return LaunchResult(
                    success=False,
                    message=f"I couldn't find {entry.name}. Check its path in apps.toml.",
                )
            resolved_path = str(candidate)
        else:
            found = self._which(expanded)
            if found is None:
                return LaunchResult(
                    success=False,
                    message=f"I couldn't find {entry.name}. Check its path in apps.toml.",
                )
            resolved_path = found

        try:
            proc = self._popen(
                [resolved_path, *entry.args],
                close_fds=True,
                creationflags=_DETACHED_FLAGS,
            )
        except OSError as exc:
            logger.warning("Failed to launch %s (%s): %s", entry.name, resolved_path, exc)
            return LaunchResult(success=False, message=f"Couldn't open {entry.name}: {exc}")

        pid = getattr(proc, "pid", None)
        try:
            exit_code = proc.wait(timeout=self._wait_s)
        except subprocess.TimeoutExpired:
            # Process is still alive after the grace period.
            return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=pid)

        if exit_code == 0:
            # Launcher exited cleanly after handing off (e.g., calc.exe -> UWP Calculator).
            return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=pid)

        if entry.verify == "none":
            # Explorer.exe returns exit code 1 even when opening a folder succeeds.
            return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=pid)

        exe_basename = Path(resolved_path).name
        if self._process_exists(exe_basename):
            return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=pid)

        return LaunchResult(
            success=False,
            message=f"{entry.name} exited immediately with code {exit_code}.",
            pid=pid,
        )
