"""TOML-backed Windows application registry with exact and fuzzy name resolution."""

from __future__ import annotations

import difflib
import importlib.resources
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError


class AppRegistryError(Exception):
    """Raised when an application registry TOML file is malformed or conflicting."""


class AppEntry(BaseModel):
    """Configuration for a launchable Windows application."""

    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    category: Literal["productive", "learning", "entertainment", "neutral", "unknown"] = "unknown"
    launch_type: Literal["exe", "aumid", "uri"]
    target: str = Field(min_length=1)
    args: list[str] = Field(default_factory=list)
    automation_allowed: bool = True
    verify: Literal["process", "none"] = "process"


def _normalize_key(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _compact_key(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())


class AppRegistry:
    """In-memory index of validated AppEntry definitions."""

    def __init__(self, entries: list[AppEntry]) -> None:
        self._by_name: dict[str, AppEntry] = {}
        self._alias_map: dict[str, AppEntry] = {}
        self._compact_map: dict[str, AppEntry | None] = {}

        for entry in entries:
            name_key = _normalize_key(entry.name)
            self._by_name[name_key] = entry

        for entry in self._by_name.values():
            keys = {_normalize_key(entry.name), *(_normalize_key(a) for a in entry.aliases if a)}
            for key in keys:
                existing = self._alias_map.get(key)
                if existing is not None and existing.name != entry.name:
                    raise AppRegistryError(
                        f"Alias '{key}' maps to both '{existing.name}' and '{entry.name}'."
                    )
                self._alias_map[key] = entry

                compact = _compact_key(key)
                if compact:
                    prev = self._compact_map.get(compact)
                    if compact not in self._compact_map:
                        self._compact_map[compact] = entry
                    elif prev is not None and prev.name != entry.name:
                        # Mark ambiguous compact forms so resolve() does not guess.
                        self._compact_map[compact] = None

    def names(self) -> list[str]:
        """Return sorted display names of registered applications."""
        return sorted(entry.name for entry in self._by_name.values())

    def entries(self) -> list[AppEntry]:
        """Return all registered application entries sorted by display name."""
        return sorted(self._by_name.values(), key=lambda entry: entry.name.lower())

    def resolve(self, spoken: str) -> AppEntry | None:
        """Resolve a spoken or typed application name via exact, compact, token, or fuzzy match."""
        key = _normalize_key(spoken)
        if not key:
            return None

        exact = self._alias_map.get(key)
        if exact is not None:
            return exact

        compact = _compact_key(key)
        compact_hit = self._compact_map.get(compact)
        if compact_hit is not None:
            return compact_hit

        # Match when spoken phrase includes a registered alias as whole tokens.
        spoken_tokens = set(key.split())
        token_candidates: dict[str, tuple[int, AppEntry]] = {}
        for alias, entry in self._alias_map.items():
            alias_tokens = alias.split()
            if alias_tokens and all(tok in spoken_tokens for tok in alias_tokens):
                score = len(alias_tokens)
                prev = token_candidates.get(entry.name)
                if prev is None or score > prev[0]:
                    token_candidates[entry.name] = (score, entry)
        if len(token_candidates) == 1:
            return next(iter(token_candidates.values()))[1]

        matches = difflib.get_close_matches(key, list(self._alias_map.keys()), n=1, cutoff=0.75)
        if matches:
            return self._alias_map[matches[0]]

        unambiguous_compacts = [k for k, v in self._compact_map.items() if v is not None]
        compact_matches = difflib.get_close_matches(compact, unambiguous_compacts, n=1, cutoff=0.8)
        if compact_matches:
            return self._compact_map[compact_matches[0]]
        return None


def _parse_toml_entries(raw_bytes: bytes, source_label: str) -> list[AppEntry]:
    try:
        data: dict[str, Any] = tomllib.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise AppRegistryError(f"Invalid TOML in {source_label}: {exc}") from exc

    raw_apps = data.get("apps", [])
    if not isinstance(raw_apps, list):
        raise AppRegistryError(f"Invalid schema in {source_label}: 'apps' must be a list.")

    entries: list[AppEntry] = []
    for idx, item in enumerate(raw_apps):
        try:
            entries.append(AppEntry.model_validate(item))
        except ValidationError as exc:
            entry_name = (
                item.get("name", f"index {idx}") if isinstance(item, dict) else f"index {idx}"
            )
            raise AppRegistryError(
                f"Invalid app entry '{entry_name}' in {source_label}: {exc}"
            ) from exc
    return entries


def load_app_registry(user_file: Path | None = None) -> AppRegistry:
    """Load packaged default apps merged with optional user overrides."""
    default_bytes = (
        importlib.resources.files("infinity.automation").joinpath("default_apps.toml").read_bytes()
    )
    merged: dict[str, AppEntry] = {
        _normalize_key(entry.name): entry
        for entry in _parse_toml_entries(default_bytes, "default_apps.toml")
    }

    if user_file is not None and user_file.exists():
        user_entries = _parse_toml_entries(user_file.read_bytes(), str(user_file))
        for entry in user_entries:
            merged[_normalize_key(entry.name)] = entry

    return AppRegistry(list(merged.values()))
