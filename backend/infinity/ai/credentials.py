"""Secure multi-key Gemini API pool backed by Windows Credential Manager."""

from __future__ import annotations

import json
import os
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from infinity.ai.schemas import AIKeyView
from infinity.sync.credentials import KeyringSecretStore, SecretStore

_LEGACY_KEY_NAME = "gemini_api_key"
_POOL_KEY_NAME = "gemini_api_key_pool"
_ENV_KEY_VARS = ("INFINITY_GEMINI_API_KEY", "GEMINI_API_KEY")


def mask_api_key(api_key: str) -> str:
    """Return a safe non-recoverable hint (prefix + last 4 chars) for UI display."""
    cleaned = api_key.strip()
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


@dataclass(frozen=True)
class KeyEntry:
    """Internal stored key record inside the Credential Manager pool."""

    id: str
    label: str
    api_key: str


class GeminiKeyStore:
    """Manages a pool of Gemini API keys with sticky active selection and cooldowns."""

    def __init__(
        self,
        store: SecretStore | None = None,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._store: SecretStore = (
            store if store is not None else KeyringSecretStore(service_name="Infinity.Gemini")
        )
        self._now = now or (lambda: datetime.now(UTC))
        self._lock = threading.RLock()
        self._cooldowns: dict[str, datetime] = {}

    def _load_pool_locked(self) -> tuple[str | None, list[KeyEntry]]:
        raw_pool = self._store.get(_POOL_KEY_NAME)
        if raw_pool and raw_pool.strip():
            try:
                parsed = json.loads(raw_pool)
                entries = [
                    KeyEntry(
                        id=str(item["id"]),
                        label=str(item.get("label") or f"Key {idx + 1}"),
                        api_key=str(item["api_key"]).strip(),
                    )
                    for idx, item in enumerate(parsed.get("keys", []))
                    if str(item.get("api_key", "")).strip()
                ]
                active_id = parsed.get("active_id")
                if entries and not any(e.id == active_id for e in entries):
                    active_id = entries[0].id
                return (str(active_id) if active_id else None), entries
            except (json.JSONDecodeError, KeyError, TypeError):
                pass

        # Migrate a legacy single-key entry transparently if present.
        legacy = self._store.get(_LEGACY_KEY_NAME)
        if legacy and legacy.strip():
            entry = KeyEntry(id="key-1", label="Primary", api_key=legacy.strip())
            self._save_pool_locked(entry.id, [entry])
            self._store.delete(_LEGACY_KEY_NAME)
            return entry.id, [entry]

        return None, []

    def _save_pool_locked(self, active_id: str | None, entries: list[KeyEntry]) -> None:
        if not entries:
            self._store.delete(_POOL_KEY_NAME)
            self._store.delete(_LEGACY_KEY_NAME)
            return
        resolved_active = active_id if any(e.id == active_id for e in entries) else entries[0].id
        payload = {
            "version": 1,
            "active_id": resolved_active,
            "keys": [{"id": e.id, "label": e.label, "api_key": e.api_key} for e in entries],
        }
        self._store.set(_POOL_KEY_NAME, json.dumps(payload))

    def _env_key(self) -> str | None:
        for env_var in _ENV_KEY_VARS:
            raw = os.environ.get(env_var, "").strip()
            if raw:
                return raw
        return None

    def _prune_cooldowns_locked(self, ref_now: datetime) -> None:
        expired = [kid for kid, until in self._cooldowns.items() if until <= ref_now]
        for kid in expired:
            del self._cooldowns[kid]

    def get_active_entry(self) -> KeyEntry | None:
        """Return the sticky active key entry, or an explicit env override if pool is empty."""
        with self._lock:
            active_id, entries = self._load_pool_locked()
            if entries:
                for entry in entries:
                    if entry.id == active_id:
                        return entry
                return entries[0]
        env_val = self._env_key()
        if env_val is not None:
            return KeyEntry(id="env", label="Environment", api_key=env_val)
        return None

    def get_api_key(self) -> str | None:
        """Return the active Gemini API key or None."""
        entry = self.get_active_entry()
        return entry.api_key if entry is not None else None

    def candidate_entries(self) -> list[KeyEntry]:
        """Return active key first followed by non-cooldown backup keys (cooldowns last)."""
        with self._lock:
            now = self._now()
            self._prune_cooldowns_locked(now)
            active_id, entries = self._load_pool_locked()
            if not entries:
                env_val = self._env_key()
                return (
                    [KeyEntry(id="env", label="Environment", api_key=env_val)]
                    if env_val is not None
                    else []
                )
            ordered = sorted(
                entries,
                key=lambda e: (
                    1 if e.id in self._cooldowns else 0,
                    0 if e.id == active_id else 1,
                ),
            )
            return ordered

    def mark_cooldown_and_pin_next(self, failed_key_id: str, *, cooldown_s: int) -> KeyEntry | None:
        """Put failed_key_id on cooldown and permanently pin the next available key."""
        with self._lock:
            now = self._now()
            self._prune_cooldowns_locked(now)
            self._cooldowns[failed_key_id] = now + timedelta(seconds=cooldown_s)
            _, entries = self._load_pool_locked()
            if not entries:
                return None
            next_entry = next(
                (e for e in entries if e.id != failed_key_id and e.id not in self._cooldowns),
                None,
            )
            if next_entry is not None:
                self._save_pool_locked(next_entry.id, entries)
            return next_entry

    def add_key(self, api_key: str, *, label: str = "") -> AIKeyView:
        """Add (or deduplicate and activate) a Gemini API key in the credential pool."""
        cleaned = api_key.strip()
        if len(cleaned) < 10:
            raise ValueError("Gemini API key looks too short.")
        with self._lock:
            _, entries = self._load_pool_locked()
            for existing in entries:
                if existing.api_key == cleaned:
                    updated = KeyEntry(
                        id=existing.id,
                        label=label.strip() or existing.label,
                        api_key=cleaned,
                    )
                    new_entries = [updated if e.id == existing.id else e for e in entries]
                    self._cooldowns.pop(existing.id, None)
                    self._save_pool_locked(updated.id, new_entries)
                    return AIKeyView(
                        id=updated.id,
                        label=updated.label,
                        masked_key=mask_api_key(updated.api_key),
                        active=True,
                        in_cooldown=False,
                    )

            key_id = f"key-{uuid.uuid4().hex[:8]}"
            resolved_label = label.strip() or f"Key {len(entries) + 1}"
            entry = KeyEntry(id=key_id, label=resolved_label, api_key=cleaned)
            entries.append(entry)
            # Activate newly added key immediately so replacing an exhausted key takes effect now.
            self._save_pool_locked(entry.id, entries)
            return AIKeyView(
                id=entry.id,
                label=entry.label,
                masked_key=mask_api_key(entry.api_key),
                active=True,
                in_cooldown=False,
            )

    def set_api_key(self, api_key: str, *, label: str = "") -> AIKeyView:
        """Add and activate a Gemini API key in the pool."""
        return self.add_key(api_key, label=label)

    def set_active_key(self, key_id: str) -> AIKeyView:
        """Pin an existing pool key as active and clear its local cooldown."""
        with self._lock:
            _, entries = self._load_pool_locked()
            target = next((e for e in entries if e.id == key_id), None)
            if target is None:
                raise LookupError(f"API key '{key_id}' was not found.")
            self._cooldowns.pop(key_id, None)
            self._save_pool_locked(key_id, entries)
            return AIKeyView(
                id=target.id,
                label=target.label,
                masked_key=mask_api_key(target.api_key),
                active=True,
                in_cooldown=False,
            )

    def remove_key(self, key_id: str) -> bool:
        """Remove a single key from the pool and return True if removed."""
        with self._lock:
            active_id, entries = self._load_pool_locked()
            remaining = [e for e in entries if e.id != key_id]
            if len(remaining) == len(entries):
                return False
            self._cooldowns.pop(key_id, None)
            next_active = (
                active_id if active_id != key_id else (remaining[0].id if remaining else None)
            )
            self._save_pool_locked(next_active, remaining)
            return True

    def delete_api_key(self) -> None:
        """Clear all stored Gemini API keys from Windows Credential Manager."""
        with self._lock:
            self._cooldowns.clear()
            self._store.delete(_POOL_KEY_NAME)
            self._store.delete(_LEGACY_KEY_NAME)

    def list_key_views(self) -> tuple[str | None, list[AIKeyView]]:
        """Return (active_key_id, safe masked AIKeyView list)."""
        with self._lock:
            now = self._now()
            self._prune_cooldowns_locked(now)
            active_id, entries = self._load_pool_locked()
            if not entries:
                env_val = self._env_key()
                if env_val is not None:
                    return "env", [
                        AIKeyView(
                            id="env",
                            label="Environment",
                            masked_key=mask_api_key(env_val),
                            active=True,
                            in_cooldown=False,
                        )
                    ]
                return None, []
            views = [
                AIKeyView(
                    id=e.id,
                    label=e.label,
                    masked_key=mask_api_key(e.api_key),
                    active=(e.id == active_id),
                    in_cooldown=(e.id in self._cooldowns),
                )
                for e in entries
            ]
            return active_id, views

    def has_api_key(self) -> bool:
        """Return True when at least one Gemini API key is configured."""
        return self.get_api_key() is not None
