"""Windows-aware application directory and configuration path resolution."""

from __future__ import annotations

import os
from pathlib import Path

from infinity import APP_NAME


def app_config_dir() -> Path:
    """Return the per-user roaming configuration directory (%APPDATA%\\Infinity)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / "AppData" / "Roaming" / APP_NAME


def app_data_dir() -> Path:
    """Return the per-user local data directory (%LOCALAPPDATA%\\Infinity)."""
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return Path(local_appdata) / APP_NAME
    return Path.home() / "AppData" / "Local" / APP_NAME


def default_config_file() -> Path:
    """Return the default TOML configuration file path."""
    return app_config_dir() / "config.toml"


def resolve_config_file() -> Path:
    """Resolve the active config file, honoring INFINITY_CONFIG_FILE when set."""
    override = os.environ.get("INFINITY_CONFIG_FILE")
    if override:
        return Path(override).expanduser()
    return default_config_file()
