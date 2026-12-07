"""Unit tests for AppStore atomic apps.toml CRUD and Windows app discovery (FS-004)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from infinity.automation.app_discovery import (
    DiscoveredApp,
    discover_installed_apps,
    scan_start_menu_shortcuts,
    scan_store_apps,
)
from infinity.automation.app_registry import AppEntry, AppRegistryError
from infinity.automation.app_store import AppStore

pytestmark = pytest.mark.unit


def test_app_store_upsert_override_and_delete(tmp_path: Path) -> None:
    apps_file = tmp_path / "apps.toml"
    store = AppStore(apps_file)

    assert any(rec.name == "Notepad" and rec.source == "default" for rec in store.list_records())

    # Add custom user app
    added = store.upsert_app(
        AppEntry(
            name="Obsidian",
            aliases=["notes", "obsidian"],
            category="productive",
            launch_type="exe",
            target=r"C:\Apps\Obsidian.exe",
        )
    )
    assert added.source == "user"
    assert added.is_override is False
    assert apps_file.exists()
    assert store.resolve("notes") is not None

    # Persists cleanly across reload
    reloaded = AppStore(apps_file)
    assert reloaded.resolve("obsidian") is not None

    # Deleting built-in default without override fails clearly
    with pytest.raises(AppRegistryError, match="built-in default"):
        store.delete_user_app("Notepad")

    # Overriding default app and resetting back to default works
    override = store.upsert_app(
        AppEntry(
            name="Notepad",
            aliases=["notepad"],
            category="neutral",
            launch_type="exe",
            target="notepad.exe",
            automation_allowed=False,
        )
    )
    assert override.is_override is True
    assert store.delete_user_app("Notepad") is True
    reset_entry = store.resolve("notepad")
    assert reset_entry is not None
    assert reset_entry.automation_allowed is True

    # Delete custom app
    assert store.delete_user_app("Obsidian") is True
    assert store.resolve("obsidian") is None
    assert store.delete_user_app("Nonexistent") is False


def test_app_store_rejects_alias_conflict_without_corrupting_file(tmp_path: Path) -> None:
    apps_file = tmp_path / "apps.toml"
    store = AppStore(apps_file)

    with pytest.raises(AppRegistryError, match="Alias"):
        store.upsert_app(
            AppEntry(
                name="FakeEditor",
                aliases=["notepad"],
                launch_type="exe",
                target="fake.exe",
            )
        )
    assert not apps_file.exists()


def test_start_menu_and_store_app_discovery(tmp_path: Path) -> None:
    programs = tmp_path / "Programs"
    programs.mkdir()
    (programs / "Postman.lnk").write_bytes(b"lnk")
    (programs / "Uninstall Postman.lnk").write_bytes(b"lnk")
    (programs / "Readme.lnk").write_bytes(b"lnk")

    def fake_resolver(lnk: Path) -> str | None:
        if lnk.stem == "Postman":
            return r"C:\Users\Dev\AppData\Local\Postman\Postman.exe"
        return r"C:\Users\Dev\unins000.exe"

    start_apps = scan_start_menu_shortcuts([programs], lnk_resolver=fake_resolver)
    assert len(start_apps) == 1
    assert start_apps[0].name == "Postman"
    assert start_apps[0].launch_type == "exe"

    def fake_ps(*_args: object, **_kwargs: object) -> SimpleNamespace:
        payload = [
            {"Name": "Spotify", "AppID": "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"},
            {"Name": "Notepad", "AppID": "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\notepad.exe"},
        ]
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload))

    store_apps = scan_store_apps(runner=fake_ps)
    assert len(store_apps) == 1
    assert store_apps[0].name == "Spotify"
    assert store_apps[0].launch_type == "aumid"

    merged = discover_installed_apps(
        {"postman"},
        start_menu_scanner=lambda: start_apps,
        store_scanner=lambda: [
            DiscoveredApp(
                name="Spotify",
                launch_type="aumid",
                target="SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
                source="store",
            )
        ],
    )
    assert [a.name for a in merged] == ["Spotify", "Postman"]
    assert merged[0].already_registered is False
    assert merged[1].already_registered is True
