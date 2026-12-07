"""Atomic TOML persistence and live-reloading store for user Windows apps."""

from __future__ import annotations

import importlib.resources
import os
import tempfile
import threading
from pathlib import Path
from typing import Literal

import tomli_w
from pydantic import BaseModel

from infinity.automation.app_registry import (
    AppEntry,
    AppRegistry,
    AppRegistryError,
    _normalize_key,
    _parse_toml_entries,
)


class AppRecord(BaseModel):
    """AppEntry enriched with provenance metadata for UI editing."""

    name: str
    aliases: list[str]
    category: Literal["productive", "learning", "entertainment", "neutral", "unknown"]
    launch_type: Literal["exe", "aumid", "uri"]
    target: str
    args: list[str]
    automation_allowed: bool
    verify: Literal["process", "none"]
    source: Literal["default", "user"]
    is_override: bool = False


def _load_default_entries() -> dict[str, AppEntry]:
    default_bytes = (
        importlib.resources.files("infinity.automation").joinpath("default_apps.toml").read_bytes()
    )
    return {
        _normalize_key(entry.name): entry
        for entry in _parse_toml_entries(default_bytes, "default_apps.toml")
    }


def _atomic_write_toml(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = tomli_w.dumps(payload)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".apps-",
        suffix=".toml.tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


class AppStore:
    """Thread-safe CRUD manager over default_apps.toml + user %APPDATA%\\Infinity\\apps.toml."""

    def __init__(self, user_file: Path) -> None:
        self._user_file = user_file
        self._lock = threading.RLock()
        self._defaults = _load_default_entries()
        self._user_entries: dict[str, AppEntry] = {}
        self._registry = AppRegistry([])
        self.reload()

    def reload(self) -> AppRegistry:
        """Reload user apps.toml and rebuild the merged AppRegistry."""
        with self._lock:
            user_entries: dict[str, AppEntry] = {}
            if self._user_file.exists():
                for entry in _parse_toml_entries(
                    self._user_file.read_bytes(), str(self._user_file)
                ):
                    user_entries[_normalize_key(entry.name)] = entry

            merged = dict(self._defaults)
            merged.update(user_entries)
            registry = AppRegistry(list(merged.values()))
            self._user_entries = user_entries
            self._registry = registry
            return registry

    def registry(self) -> AppRegistry:
        """Return the current live merged AppRegistry."""
        with self._lock:
            return self._registry

    def resolve(self, spoken: str) -> AppEntry | None:
        """Resolve an app name against the live registry (satisfies AppResolver protocol)."""
        return self.registry().resolve(spoken)

    def names(self) -> list[str]:
        """Return sorted display names of all registered applications."""
        return self.registry().names()

    def list_records(self) -> list[AppRecord]:
        """Return all apps with default/user provenance metadata sorted by display name."""
        with self._lock:
            merged = dict(self._defaults)
            merged.update(self._user_entries)
            records: list[AppRecord] = []
            for key, entry in merged.items():
                is_user = key in self._user_entries
                is_default = key in self._defaults
                records.append(
                    AppRecord(
                        name=entry.name,
                        aliases=list(entry.aliases),
                        category=entry.category,
                        launch_type=entry.launch_type,
                        target=entry.target,
                        args=list(entry.args),
                        automation_allowed=entry.automation_allowed,
                        verify=entry.verify,
                        source="user" if is_user else "default",
                        is_override=is_user and is_default,
                    )
                )
            return sorted(records, key=lambda rec: rec.name.lower())

    def upsert_app(self, entry: AppEntry) -> AppRecord:
        """Validate, atomically persist, and reload a user application entry or override."""
        key = _normalize_key(entry.name)
        if not key:
            raise AppRegistryError("Application name must not be empty.")

        with self._lock:
            next_user = dict(self._user_entries)
            next_user[key] = entry

            merged = dict(self._defaults)
            merged.update(next_user)
            # Validate alias uniqueness across defaults + user before touching disk.
            next_registry = AppRegistry(list(merged.values()))

            serialized = [
                item.model_dump()
                for item in sorted(next_user.values(), key=lambda e: e.name.lower())
            ]
            _atomic_write_toml(self._user_file, {"apps": serialized})

            self._user_entries = next_user
            self._registry = next_registry
            return AppRecord(
                name=entry.name,
                aliases=list(entry.aliases),
                category=entry.category,
                launch_type=entry.launch_type,
                target=entry.target,
                args=list(entry.args),
                automation_allowed=entry.automation_allowed,
                verify=entry.verify,
                source="user",
                is_override=key in self._defaults,
            )

    def delete_user_app(self, name: str) -> bool:
        """Delete a custom user app or reset a user override back to default."""
        key = _normalize_key(name)
        with self._lock:
            if key not in self._user_entries:
                if key in self._defaults:
                    raise AppRegistryError(
                        f"'{name}' is a built-in default app. "
                        "Disable automation instead of deleting."
                    )
                return False

            next_user = dict(self._user_entries)
            del next_user[key]

            merged = dict(self._defaults)
            merged.update(next_user)
            next_registry = AppRegistry(list(merged.values()))

            serialized = [
                item.model_dump()
                for item in sorted(next_user.values(), key=lambda e: e.name.lower())
            ]
            _atomic_write_toml(self._user_file, {"apps": serialized})

            self._user_entries = next_user
            self._registry = next_registry
            return True
