"""Unit tests for Windows application directory and config path resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from infinity import APP_NAME
from infinity.config.paths import (
    app_config_dir,
    app_data_dir,
    default_config_file,
    resolve_config_file,
)

pytestmark = pytest.mark.unit


def test_dirs_follow_windows_env_vars(tmp_path: Path) -> None:
    assert app_config_dir() == tmp_path / "roaming" / APP_NAME
    assert app_data_dir() == tmp_path / "local" / APP_NAME
    assert default_config_file() == tmp_path / "roaming" / APP_NAME / "config.toml"
    assert resolve_config_file() == default_config_file()


def test_dirs_fallback_when_env_vars_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))

    assert app_config_dir() == tmp_path / "home" / "AppData" / "Roaming" / APP_NAME
    assert app_data_dir() == tmp_path / "home" / "AppData" / "Local" / APP_NAME


def test_config_file_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    custom = tmp_path / "custom" / "my_config.toml"
    monkeypatch.setenv("INFINITY_CONFIG_FILE", str(custom))

    assert resolve_config_file() == custom
