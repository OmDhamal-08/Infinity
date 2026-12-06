"""Unit tests for typed Settings loading, nested voice config, and directory creation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from infinity.config.paths import default_config_file
from infinity.config.settings import ensure_directories, load_settings

pytestmark = pytest.mark.unit


def test_defaults_when_config_file_missing(tmp_path: Path) -> None:
    assert not default_config_file().exists()
    settings = load_settings()

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.log_to_console is True
    assert settings.resolved_data_dir == tmp_path / "local" / "Infinity"
    assert settings.resolved_log_dir == tmp_path / "local" / "Infinity" / "logs"
    assert settings.resolved_model_dir == tmp_path / "local" / "Infinity" / "models"
    assert settings.resolved_apps_file == tmp_path / "roaming" / "Infinity" / "apps.toml"
    assert settings.voice.wake_word_engine == "stt"
    assert settings.voice.wake_word_model == "hey_infinity"
    assert settings.voice.stt_device == "auto"


def test_toml_config_loads_including_voice_table(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'environment = "production"\n'
        'log_level = "WARNING"\n'
        "log_to_console = false\n"
        "\n[voice]\n"
        'stt_device = "cpu"\n'
        "wake_word_threshold = 0.65\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("INFINITY_CONFIG_FILE", str(cfg))

    settings = load_settings()
    assert settings.environment == "production"
    assert settings.log_level == "WARNING"
    assert settings.log_to_console is False
    assert settings.voice.stt_device == "cpu"
    assert settings.voice.wake_word_threshold == 0.65


def test_env_overrides_toml_and_nested_voice(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text('log_level = "WARNING"\n[voice]\nstt_device = "cuda"\n', encoding="utf-8")
    monkeypatch.setenv("INFINITY_CONFIG_FILE", str(cfg))
    monkeypatch.setenv("INFINITY_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("INFINITY_VOICE__STT_DEVICE", "cpu")

    settings = load_settings()
    assert settings.log_level == "DEBUG"
    assert settings.voice.stt_device == "cpu"


def test_init_kwargs_override_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFINITY_LOG_LEVEL", "DEBUG")

    settings = load_settings(log_level="ERROR")
    assert settings.log_level == "ERROR"


def test_invalid_settings_raise_validation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INFINITY_LOG_LEVEL", "LOUD")
    with pytest.raises(ValidationError):
        load_settings()

    monkeypatch.delenv("INFINITY_LOG_LEVEL")
    monkeypatch.setenv("INFINITY_VOICE__WAKE_WORD_THRESHOLD", "1.5")
    with pytest.raises(ValidationError):
        load_settings()


def test_custom_dirs_and_ensure_directories(tmp_path: Path) -> None:
    data_dir = tmp_path / "custom_data"
    log_dir = tmp_path / "custom_logs"
    model_dir = tmp_path / "custom_models"

    settings = load_settings(data_dir=data_dir, log_dir=log_dir, model_dir=model_dir)
    assert settings.resolved_data_dir == data_dir
    assert settings.resolved_log_dir == log_dir
    assert settings.resolved_model_dir == model_dir

    ensure_directories(settings)
    assert data_dir.is_dir()
    assert log_dir.is_dir()
    assert model_dir.is_dir()
