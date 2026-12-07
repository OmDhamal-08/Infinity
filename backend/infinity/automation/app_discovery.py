"""On-demand discovery of installed Windows applications (Start Menu shortcuts & Store apps)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

logger = logging.getLogger("infinity.automation.app_discovery")

_IGNORE_KEYWORDS = (
    "uninstall",
    "readme",
    "help",
    "manual",
    "documentation",
    "release notes",
    "website",
    "license",
    "changelog",
)


class DiscoveredApp(BaseModel):
    """Candidate Windows application discovered for optional import into apps.toml."""

    name: str
    launch_type: Literal["exe", "aumid"]
    target: str
    source: Literal["start_menu", "store"]
    already_registered: bool = False


def _is_ignored_name(name: str) -> bool:
    lower = name.strip().lower()
    if not lower:
        return True
    return any(keyword in lower for keyword in _IGNORE_KEYWORDS)


def _default_start_menu_dirs() -> list[Path]:
    dirs: list[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        dirs.append(Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    programdata = os.environ.get("PROGRAMDATA")
    if programdata:
        dirs.append(Path(programdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return [d for d in dirs if d.is_dir()]


def _default_resolve_lnk(lnk_path: Path) -> str | None:  # pragma: no cover
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return None

    pythoncom.CoInitialize()
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(lnk_path))
        target = str(getattr(shortcut, "Targetpath", "") or "").strip()
        return target or None
    except Exception:
        logger.debug("Failed to resolve shortcut %s", lnk_path, exc_info=True)
        return None
    finally:
        pythoncom.CoUninitialize()


def scan_start_menu_shortcuts(
    directories: list[Path] | None = None,
    *,
    lnk_resolver: Callable[[Path], str | None] = _default_resolve_lnk,
) -> list[DiscoveredApp]:
    """Scan Windows Start Menu .lnk shortcuts and return executable candidates."""
    roots = directories if directories is not None else _default_start_menu_dirs()
    results: list[DiscoveredApp] = []
    seen_names: set[str] = set()

    for root in roots:
        if not root.is_dir():
            continue
        for lnk in sorted(root.rglob("*.lnk")):
            name = lnk.stem.strip()
            if _is_ignored_name(name):
                continue
            key = name.lower()
            if key in seen_names:
                continue

            target = lnk_resolver(lnk)
            if not target:
                continue
            target_path = Path(target)
            if target_path.suffix.lower() != ".exe":
                continue
            if _is_ignored_name(target_path.stem):
                continue

            seen_names.add(key)
            results.append(
                DiscoveredApp(
                    name=name,
                    launch_type="exe",
                    target=str(target_path),
                    source="start_menu",
                )
            )
    return results


def scan_store_apps(
    *,
    runner: Callable[..., Any] = subprocess.run,
) -> list[DiscoveredApp]:
    """Discover installed Microsoft Store AUMIDs via Get-StartApps."""
    if os.name != "nt":
        return []
    try:
        completed = runner(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            timeout=6.0,
            check=False,
        )
    except Exception:
        logger.debug("Get-StartApps discovery failed.", exc_info=True)
        return []

    if completed.returncode != 0 or not (completed.stdout or "").strip():
        return []

    try:
        raw = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return []

    items = raw if isinstance(raw, list) else [raw]
    discovered: list[DiscoveredApp] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name", "")).strip()
        app_id = str(item.get("AppID", "")).strip()
        # Only include real UWP/Store AUMIDs (contain '!'); exe shortcuts come from Start Menu.
        if not name or not app_id or "!" not in app_id:
            continue
        if _is_ignored_name(name):
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        discovered.append(
            DiscoveredApp(
                name=name,
                launch_type="aumid",
                target=app_id,
                source="store",
            )
        )
    return discovered


def discover_installed_apps(
    registered_names: set[str] | None = None,
    *,
    include_store: bool = True,
    start_menu_scanner: Callable[[], list[DiscoveredApp]] = scan_start_menu_shortcuts,
    store_scanner: Callable[[], list[DiscoveredApp]] = scan_store_apps,
) -> list[DiscoveredApp]:
    """Return deduplicated installed Windows apps annotated with registration status."""
    existing = {name.strip().lower() for name in (registered_names or set())}
    combined: dict[str, DiscoveredApp] = {}

    for app in start_menu_scanner():
        combined[app.name.lower()] = app.model_copy(
            update={"already_registered": app.name.lower() in existing}
        )

    if include_store:
        for app in store_scanner():
            key = app.name.lower()
            if key not in combined:
                combined[key] = app.model_copy(update={"already_registered": key in existing})

    return sorted(combined.values(), key=lambda item: (item.already_registered, item.name.lower()))
