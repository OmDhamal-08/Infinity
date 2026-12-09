"""Secure token storage backed by Windows Credential Manager (keyring)."""

from __future__ import annotations

import logging
from typing import Protocol

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

logger = logging.getLogger("infinity.sync.credentials")


class SecretStore(Protocol):
    """Protocol for storing sensitive tokens outside config files and SQLite."""

    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str) -> None: ...
    def delete(self, key: str) -> None: ...


class KeyringSecretStore:
    """Stores Supabase session tokens in Windows Credential Manager via keyring."""

    def __init__(self, service_name: str = "Infinity.Supabase") -> None:
        self._service_name = service_name

    def get(self, key: str) -> str | None:
        try:
            return keyring.get_password(self._service_name, key)
        except KeyringError:
            logger.warning("Failed to read secret '%s' from system keyring.", key, exc_info=True)
            return None

    def set(self, key: str, value: str) -> None:
        keyring.set_password(self._service_name, key, value)

    def delete(self, key: str) -> None:
        try:
            keyring.delete_password(self._service_name, key)
        except PasswordDeleteError:
            pass
        except KeyringError:
            logger.debug("Ignoring keyring delete error for '%s'.", key, exc_info=True)


class MemorySecretStore:
    """In-memory SecretStore used in isolated unit and integration tests."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self._data.get(key)

    def set(self, key: str, value: str) -> None:
        self._data[key] = value

    def delete(self, key: str) -> None:
        self._data.pop(key, None)
