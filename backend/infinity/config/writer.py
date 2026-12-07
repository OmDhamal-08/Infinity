"""Atomic TOML configuration persistence with Pydantic validation."""

from __future__ import annotations

import os
import tempfile
import tomllib
from pathlib import Path
from typing import Any

import tomli_w

from infinity.config.paths import resolve_config_file
from infinity.config.settings import Settings, load_settings


def _normalize_toml_value(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, tuple):
        return [_normalize_toml_value(item) for item in value]
    if isinstance(value, list):
        return [_normalize_toml_value(item) for item in value]
    if isinstance(value, dict):
        return {
            str(key): _normalize_toml_value(val) for key, val in value.items() if val is not None
        }
    return value


def _deep_merge(target: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = dict(target)
    for key, value in updates.items():
        if value is None:
            merged.pop(key, None)
            continue
        if isinstance(value, dict):
            existing = merged.get(key)
            base_section = dict(existing) if isinstance(existing, dict) else {}
            merged[key] = _deep_merge(base_section, value)
        else:
            merged[key] = _normalize_toml_value(value)
    return merged


def read_config_toml(path: Path | None = None) -> dict[str, Any]:
    """Read the TOML configuration file into a dictionary, or {} if missing."""
    config_path = path if path is not None else resolve_config_file()
    if not config_path.exists():
        return {}
    return tomllib.loads(config_path.read_text(encoding="utf-8"))


def write_config_toml(data: dict[str, Any], path: Path | None = None) -> Path:
    """Validate and atomically write a TOML dictionary to the config file."""
    config_path = path if path is not None else resolve_config_file()
    clean_data = _normalize_toml_value(data)
    # Validate merged payload against Settings before touching disk.
    Settings.model_validate(clean_data)

    config_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = tomli_w.dumps(clean_data)

    fd, tmp_name = tempfile.mkstemp(
        prefix=".config-",
        suffix=".toml.tmp",
        dir=str(config_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, config_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return config_path


def update_config_file(updates: dict[str, Any], path: Path | None = None) -> Settings:
    """Merge partial updates into config.toml atomically and return reloaded Settings."""
    config_path = path if path is not None else resolve_config_file()
    current = read_config_toml(config_path)
    merged = _deep_merge(current, updates)
    write_config_toml(merged, config_path)
    return load_settings()
