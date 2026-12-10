"""Chrome and Edge Native Messaging manifest and HKCU registry installer."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from infinity.config.paths import app_data_dir

NATIVE_HOST_NAME = "com.infinity.activity"
_EXT_ID_RE = re.compile(r"^[a-p]{32}$")

_CHROME_REG_PATH = rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}"
_EDGE_REG_PATH = rf"Software\Microsoft\Edge\NativeMessagingHosts\{NATIVE_HOST_NAME}"


class NativeHostRegistration(BaseModel):
    """Status and filesystem paths for Chrome/Edge Native Messaging registration."""

    host_name: str = NATIVE_HOST_NAME
    registered: bool
    chrome_registered: bool
    edge_registered: bool
    manifest_path: str
    launcher_path: str
    extension_id: str


def native_messaging_dir() -> Path:
    return app_data_dir() / "native-messaging"


def native_manifest_path() -> Path:
    return native_messaging_dir() / f"{NATIVE_HOST_NAME}.json"


def native_launcher_path() -> Path:
    return native_messaging_dir() / "launch_native_host.cmd"


def validate_extension_id(extension_id: str) -> str:
    cleaned = extension_id.strip().lower()
    if not _EXT_ID_RE.match(cleaned):
        raise ValueError(
            "Extension ID must be the 32-character lowercase Chrome/Edge extension ID "
            "(letters a-p)."
        )
    return cleaned


def _resolve_launcher_command() -> str:
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        return f'"{exe}" native-host'
    python_exe = Path(sys.executable).resolve()
    return f'"{python_exe}" -m infinity native-host'


def _read_hkcu_value(subkey: str) -> str | None:
    if sys.platform != "win32":  # pragma: no cover
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, "")
            return str(value) if value else None
    except OSError:
        return None


def _write_hkcu_value(subkey: str, value: str) -> None:
    if sys.platform != "win32":  # pragma: no cover
        return
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, value)


def get_registration_status(
    *,
    manifest_path: Path | None = None,
    launcher_path: Path | None = None,
    reg_reader: Any = None,
) -> NativeHostRegistration:
    manifest = manifest_path or native_manifest_path()
    launcher = launcher_path or native_launcher_path()
    read_reg = reg_reader or _read_hkcu_value

    chrome_val = read_reg(_CHROME_REG_PATH)
    edge_val = read_reg(_EDGE_REG_PATH)
    expected = str(manifest)
    manifest_exists = manifest.is_file() and launcher.is_file()

    ext_id = ""
    if manifest_exists:
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            origins = data.get("allowed_origins") or []
            if origins and isinstance(origins[0], str):
                ext_id = origins[0].removeprefix("chrome-extension://").rstrip("/")
        except Exception:
            ext_id = ""

    chrome_ok = bool(
        manifest_exists
        and chrome_val
        and os.path.normcase(chrome_val) == os.path.normcase(expected)
    )
    edge_ok = bool(
        manifest_exists and edge_val and os.path.normcase(edge_val) == os.path.normcase(expected)
    )
    return NativeHostRegistration(
        registered=chrome_ok or edge_ok,
        chrome_registered=chrome_ok,
        edge_registered=edge_ok,
        manifest_path=expected,
        launcher_path=str(launcher),
        extension_id=ext_id,
    )


def register_native_host(
    extension_id: str,
    *,
    register_chrome: bool = True,
    register_edge: bool = True,
    manifest_path: Path | None = None,
    launcher_path: Path | None = None,
    reg_writer: Any = None,
    reg_reader: Any = None,
) -> NativeHostRegistration:
    """Write the Native Messaging manifest/launcher and register HKCU keys."""
    clean_id = validate_extension_id(extension_id)
    if not register_chrome and not register_edge:
        raise ValueError("Select at least one browser (Chrome or Edge) to register.")

    manifest = manifest_path or native_manifest_path()
    launcher = launcher_path or native_launcher_path()
    manifest.parent.mkdir(parents=True, exist_ok=True)

    cmd_body = f"@echo off\r\n{_resolve_launcher_command()}\r\n"
    launcher.write_text(cmd_body, encoding="utf-8")

    manifest_payload = {
        "name": NATIVE_HOST_NAME,
        "description": "Infinity local-first website domain activity bridge",
        "path": str(launcher),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{clean_id}/"],
    }
    manifest.write_text(json.dumps(manifest_payload, indent=2), encoding="utf-8")

    write_reg = reg_writer or _write_hkcu_value
    if register_chrome:
        write_reg(_CHROME_REG_PATH, str(manifest))
    if register_edge:
        write_reg(_EDGE_REG_PATH, str(manifest))

    return get_registration_status(
        manifest_path=manifest,
        launcher_path=launcher,
        reg_reader=reg_reader,
    )
