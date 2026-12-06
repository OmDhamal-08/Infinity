"""Unit tests for TOML-backed AppRegistry loading, overrides, and resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from infinity.automation.app_registry import AppRegistryError, load_app_registry

pytestmark = pytest.mark.unit


def test_load_defaults_and_resolve_exact_and_fuzzy() -> None:
    registry = load_app_registry(None)
    assert "Notepad" in registry.names()
    assert "VS Code" in registry.names()

    notepad = registry.resolve("notepad")
    assert notepad is not None
    assert notepad.name == "Notepad"

    vscode = registry.resolve("vs code")
    assert vscode is not None
    assert vscode.name == "VS Code"

    fuzzy = registry.resolve("notepd")
    assert fuzzy is not None
    assert fuzzy.name == "Notepad"

    compact_vscode = registry.resolve("v s code")
    assert compact_vscode is not None
    assert compact_vscode.name == "VS Code"

    compact_notepad = registry.resolve("note pad")
    assert compact_notepad is not None
    assert compact_notepad.name == "Notepad"

    token_chrome = registry.resolve("google chrome browser")
    assert token_chrome is not None
    assert token_chrome.name == "Chrome"

    assert registry.resolve("nonexistent-xyz-app") is None
    assert registry.resolve("   ") is None


def test_user_file_overrides_and_adds_apps(tmp_path: Path) -> None:
    user_toml = tmp_path / "apps.toml"
    user_toml.write_text(
        """
[[apps]]
name = "Notepad"
aliases = ["notes"]
launch_type = "exe"
target = "notepad.exe"

[[apps]]
name = "Spotify"
aliases = ["music"]
category = "entertainment"
launch_type = "uri"
target = "spotify:"
""",
        encoding="utf-8",
    )
    registry = load_app_registry(user_toml)
    assert "Spotify" in registry.names()
    assert registry.resolve("notes") is not None
    assert registry.resolve("music") is not None


def test_duplicate_alias_raises_app_registry_error(tmp_path: Path) -> None:
    user_toml = tmp_path / "apps.toml"
    user_toml.write_text(
        """
[[apps]]
name = "CustomBrowser"
aliases = ["browser"]
launch_type = "exe"
target = "custom.exe"
""",
        encoding="utf-8",
    )
    with pytest.raises(AppRegistryError, match="browser"):
        load_app_registry(user_toml)


def test_invalid_toml_and_schema_errors(tmp_path: Path) -> None:
    bad_toml = tmp_path / "bad.toml"
    bad_toml.write_text("[[apps]\nname = ", encoding="utf-8")
    with pytest.raises(AppRegistryError, match="Invalid TOML"):
        load_app_registry(bad_toml)

    bad_schema = tmp_path / "bad_schema.toml"
    bad_schema.write_text(
        '[[apps]]\nname = "Broken"\nlaunch_type = "bogus"\ntarget = "x.exe"\n',
        encoding="utf-8",
    )
    with pytest.raises(AppRegistryError, match="Broken"):
        load_app_registry(bad_schema)
