"""Atomic TOML persistence for Gmail shortcuts, Website bookmarks, and Folder bookmarks."""

from __future__ import annotations

import difflib
import os
import re
import tempfile
import threading
import tomllib
from pathlib import Path
from typing import Any, TypeVar

import tomli_w
from pydantic import BaseModel, Field

from infinity.automation.browser_controller import BrowserKind, validate_http_url

_T = TypeVar("_T")


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "shortcut"


def _normalize(value: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", value.strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def singular_plural_variants(key: str) -> set[str]:
    """Generate simple singular/plural variants for natural voice & text matching."""
    norm = _normalize(key)
    if not norm:
        return set()
    variants = {norm}
    parts = norm.split()
    last = parts[-1]
    prefix = " ".join(parts[:-1])

    def _join(word: str) -> str:
        return f"{prefix} {word}".strip()

    if len(last) > 3 and last.endswith("ies"):
        variants.add(_join(last[:-3] + "y"))
    elif len(last) > 3 and last.endswith("es"):
        variants.add(_join(last[:-2]))
        variants.add(_join(last[:-1]))
    elif len(last) > 2 and last.endswith("s") and not last.endswith("ss"):
        variants.add(_join(last[:-1]))
    else:
        if last.endswith("y") and len(last) > 2:
            variants.add(_join(last[:-1] + "ies"))
        variants.add(_join(last + "s"))
    return variants


def _atomic_write_toml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = tomli_w.dumps(data)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".automation-",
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


class GmailShortcut(BaseModel):
    """Named Gmail account shortcut launching Chrome/Edge with --profile-directory and mail/u/N."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    account_index: int = Field(default=0, ge=0, le=20)


class WebsiteBookmark(BaseModel):
    """Named website bookmark opening a validated http/https URL in a chosen browser profile."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    url: str = Field(min_length=1)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None


class FolderBookmark(BaseModel):
    """Named Windows folder bookmark for one-click and voice-driven opening."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    path: str = Field(min_length=1)


class _AutomationFileModel(BaseModel):
    gmail_shortcuts: list[GmailShortcut] = Field(default_factory=list)
    website_bookmarks: list[WebsiteBookmark] = Field(default_factory=list)
    folder_bookmarks: list[FolderBookmark] = Field(default_factory=list)


class AutomationStore:
    """Thread-safe CRUD store for %APPDATA%\\Infinity\\automation.toml."""

    def __init__(self, file_path: Path) -> None:
        self._file_path = file_path
        self._lock = threading.RLock()
        self._gmail: dict[str, GmailShortcut] = {}
        self._websites: dict[str, WebsiteBookmark] = {}
        self._folders: dict[str, FolderBookmark] = {}
        self.reload()

    def reload(self) -> None:
        with self._lock:
            if not self._file_path.exists():
                self._gmail = {}
                self._websites = {}
                self._folders = {}
                return
            raw = tomllib.loads(self._file_path.read_text(encoding="utf-8"))
            parsed = _AutomationFileModel.model_validate(raw)
            self._gmail = {item.id: item for item in parsed.gmail_shortcuts}
            self._websites = {item.id: item for item in parsed.website_bookmarks}
            self._folders = {item.id: item for item in parsed.folder_bookmarks}

    def _save_locked(self) -> None:
        gmail_rows: list[dict[str, Any]] = []
        for item in sorted(self._gmail.values(), key=lambda s: s.name.lower()):
            dumped = item.model_dump()
            if dumped.get("profile_directory") is None:
                dumped.pop("profile_directory", None)
            gmail_rows.append(dumped)

        website_rows: list[dict[str, Any]] = []
        for item in sorted(self._websites.values(), key=lambda w: w.name.lower()):
            dumped = item.model_dump()
            if dumped.get("profile_directory") is None:
                dumped.pop("profile_directory", None)
            website_rows.append(dumped)

        folder_rows = [
            item.model_dump()
            for item in sorted(self._folders.values(), key=lambda f: f.name.lower())
        ]
        _atomic_write_toml(
            self._file_path,
            {
                "gmail_shortcuts": gmail_rows,
                "website_bookmarks": website_rows,
                "folder_bookmarks": folder_rows,
            },
        )

    @staticmethod
    def _resolve_from_lookup(query: str, lookup: dict[str, _T]) -> tuple[_T | None, bool]:
        key = _normalize(query)
        if not key or not lookup:
            return None, False
        for variant in singular_plural_variants(key):
            hit = lookup.get(variant)
            if hit is not None:
                return hit, True
        matches = difflib.get_close_matches(key, list(lookup.keys()), n=1, cutoff=0.76)
        if matches:
            return lookup[matches[0]], False
        return None, False

    def list_gmail_shortcuts(self) -> list[GmailShortcut]:
        with self._lock:
            return sorted(self._gmail.values(), key=lambda s: s.name.lower())

    def get_gmail_shortcut(self, shortcut_id: str) -> GmailShortcut | None:
        with self._lock:
            return self._gmail.get(shortcut_id)

    def upsert_gmail_shortcut(
        self,
        *,
        name: str,
        aliases: list[str] | None = None,
        browser: BrowserKind = "chrome",
        profile_directory: str | None = None,
        account_index: int = 0,
        shortcut_id: str | None = None,
    ) -> GmailShortcut:
        sid = (shortcut_id or "").strip() or _slugify(name)
        shortcut = GmailShortcut(
            id=sid,
            name=name.strip(),
            aliases=[a.strip() for a in (aliases or []) if a.strip()],
            browser=browser,
            profile_directory=profile_directory.strip() if profile_directory else None,
            account_index=account_index,
        )
        with self._lock:
            self._gmail[sid] = shortcut
            self._save_locked()
            return shortcut

    def delete_gmail_shortcut(self, shortcut_id: str) -> bool:
        with self._lock:
            if shortcut_id not in self._gmail:
                return False
            del self._gmail[shortcut_id]
            self._save_locked()
            return True

    def resolve_gmail_shortcut(self, query: str) -> GmailShortcut | None:
        with self._lock:
            lookup: dict[str, GmailShortcut] = {}
            for item in self._gmail.values():
                for candidate in (item.id, item.name, *item.aliases):
                    for variant in singular_plural_variants(candidate):
                        lookup[variant] = item
        hit, _ = self._resolve_from_lookup(query, lookup)
        return hit

    def list_website_bookmarks(self) -> list[WebsiteBookmark]:
        with self._lock:
            return sorted(self._websites.values(), key=lambda w: w.name.lower())

    def get_website_bookmark(self, bookmark_id: str) -> WebsiteBookmark | None:
        with self._lock:
            return self._websites.get(bookmark_id)

    def upsert_website_bookmark(
        self,
        *,
        name: str,
        url: str,
        aliases: list[str] | None = None,
        browser: BrowserKind = "chrome",
        profile_directory: str | None = None,
        bookmark_id: str | None = None,
    ) -> WebsiteBookmark:
        validated_url = validate_http_url(url)
        bid = (bookmark_id or "").strip() or _slugify(name)
        bookmark = WebsiteBookmark(
            id=bid,
            name=name.strip(),
            aliases=[a.strip() for a in (aliases or []) if a.strip()],
            url=validated_url,
            browser=browser,
            profile_directory=profile_directory.strip() if profile_directory else None,
        )
        with self._lock:
            self._websites[bid] = bookmark
            self._save_locked()
            return bookmark

    def delete_website_bookmark(self, bookmark_id: str) -> bool:
        with self._lock:
            if bookmark_id not in self._websites:
                return False
            del self._websites[bookmark_id]
            self._save_locked()
            return True

    def resolve_website_bookmark(self, query: str) -> WebsiteBookmark | None:
        with self._lock:
            lookup: dict[str, WebsiteBookmark] = {}
            for item in self._websites.values():
                for candidate in (item.id, item.name, *item.aliases):
                    for variant in singular_plural_variants(candidate):
                        lookup[variant] = item
        hit, _ = self._resolve_from_lookup(query, lookup)
        return hit

    def list_folder_bookmarks(self) -> list[FolderBookmark]:
        with self._lock:
            return sorted(self._folders.values(), key=lambda f: f.name.lower())

    def get_folder_bookmark(self, bookmark_id: str) -> FolderBookmark | None:
        with self._lock:
            return self._folders.get(bookmark_id)

    def upsert_folder_bookmark(
        self,
        *,
        name: str,
        path: str,
        aliases: list[str] | None = None,
        bookmark_id: str | None = None,
    ) -> FolderBookmark:
        bid = (bookmark_id or "").strip() or _slugify(name)
        bookmark = FolderBookmark(
            id=bid,
            name=name.strip(),
            aliases=[a.strip() for a in (aliases or []) if a.strip()],
            path=path.strip(),
        )
        with self._lock:
            self._folders[bid] = bookmark
            self._save_locked()
            return bookmark

    def delete_folder_bookmark(self, bookmark_id: str) -> bool:
        with self._lock:
            if bookmark_id not in self._folders:
                return False
            del self._folders[bookmark_id]
            self._save_locked()
            return True

    def resolve_folder_bookmark(self, query: str) -> FolderBookmark | None:
        with self._lock:
            lookup: dict[str, FolderBookmark] = {}
            for item in self._folders.values():
                for candidate in (item.id, item.name, *item.aliases):
                    for variant in singular_plural_variants(candidate):
                        lookup[variant] = item
        hit, _ = self._resolve_from_lookup(query, lookup)
        return hit

    def folder_bookmark_map(self) -> dict[str, str]:
        """Return normalized alias -> path map (including singular/plural) for FileController."""
        mapping: dict[str, str] = {}
        with self._lock:
            for item in self._folders.values():
                for candidate in (item.name, *item.aliases):
                    for variant in singular_plural_variants(candidate):
                        mapping[variant] = item.path
        return mapping

    def vocabulary_names(self) -> list[str]:
        """Return shortcut and bookmark names for dynamic Whisper prompting."""
        with self._lock:
            names = (
                [s.name for s in self._gmail.values()]
                + [w.name for w in self._websites.values()]
                + [f.name for f in self._folders.values()]
            )
        return sorted(set(names))
