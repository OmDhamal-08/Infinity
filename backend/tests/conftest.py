"""Shared pytest fixtures for the Infinity backend test suite."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Capture the real model directory before per-test isolation overrides LOCALAPPDATA.
_ENV_TEST_MODEL_DIR = os.environ.get("INFINITY_TEST_MODEL_DIR")
if _ENV_TEST_MODEL_DIR:
    REAL_MODEL_DIR = Path(_ENV_TEST_MODEL_DIR)
else:
    _LOCAL = os.environ.get("LOCALAPPDATA")
    if _LOCAL:
        REAL_MODEL_DIR = Path(_LOCAL) / "Infinity" / "models"
    else:
        REAL_MODEL_DIR = Path.home() / "AppData" / "Local" / "Infinity" / "models"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isolate Windows app directories, INFINITY_* env vars, and CWD per test."""
    for key in list(os.environ):
        if key.startswith("INFINITY_") or key == "GEMINI_API_KEY":
            monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.chdir(tmp_path)
