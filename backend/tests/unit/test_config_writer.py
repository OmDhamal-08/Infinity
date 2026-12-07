"""Unit tests for atomic TOML configuration persistence."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from infinity.config.writer import read_config_toml, update_config_file, write_config_toml

pytestmark = pytest.mark.unit


def test_read_config_toml_returns_empty_when_missing(tmp_path: Path) -> None:
    assert read_config_toml(tmp_path / "missing.toml") == {}


def test_update_config_file_creates_and_merges_atomically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_path = tmp_path / "Infinity" / "config.toml"
    monkeypatch.setenv("INFINITY_CONFIG_FILE", str(cfg_path))

    first = update_config_file(
        {
            "log_level": "DEBUG",
            "desktop": {"theme": "light", "auto_start_voice": True},
            "voice": {"input_device": 2, "vad_threshold": 0.6},
        }
    )
    assert cfg_path.exists()
    assert first.log_level == "DEBUG"
    assert first.desktop.theme == "light"
    assert first.desktop.auto_start_voice is True
    assert first.voice.input_device == 2
    assert first.voice.vad_threshold == 0.6

    # Partial update preserves unrelated keys and removes None keys cleanly.
    second = update_config_file({"voice": {"input_device": None, "silence_end_ms": 900}})
    assert second.log_level == "DEBUG"
    assert second.desktop.theme == "light"
    assert second.voice.input_device is None
    assert second.voice.vad_threshold == 0.6
    assert second.voice.silence_end_ms == 900


def test_write_config_toml_rejects_invalid_values_without_corrupting(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.toml"
    write_config_toml({"log_level": "INFO"}, cfg_path)
    original = cfg_path.read_text(encoding="utf-8")

    with pytest.raises(ValidationError):
        write_config_toml({"voice": {"vad_threshold": 9.5}}, cfg_path)

    assert cfg_path.read_text(encoding="utf-8") == original
