"""Deterministic activity classification combining user rules, AppStore, and defaults."""

from __future__ import annotations

import re
import threading
from pathlib import PureWindowsPath
from urllib.parse import urlparse

from infinity.automation.app_store import AppStore
from infinity.monitoring.repository import (
    ActivityCategory,
    ActivityKind,
    ActivityRepository,
    RuleKind,
)

_HOST_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$"
)

_DEFAULT_APP_CATEGORIES: dict[str, ActivityCategory] = {
    "code.exe": "productive",
    "devenv.exe": "productive",
    "pycharm64.exe": "productive",
    "idea64.exe": "productive",
    "webstorm64.exe": "productive",
    "clion64.exe": "productive",
    "cursor.exe": "productive",
    "zed.exe": "productive",
    "windowsterminal.exe": "productive",
    "wt.exe": "productive",
    "powershell.exe": "productive",
    "pwsh.exe": "productive",
    "cmd.exe": "productive",
    "notion.exe": "productive",
    "obsidian.exe": "productive",
    "excel.exe": "productive",
    "winword.exe": "productive",
    "powerpnt.exe": "productive",
    "figma.exe": "productive",
    "postman.exe": "productive",
    "docker desktop.exe": "productive",
    "anki.exe": "learning",
    "spotify.exe": "entertainment",
    "vlc.exe": "entertainment",
    "steam.exe": "entertainment",
    "steamwebhelper.exe": "entertainment",
    "epicgameslauncher.exe": "entertainment",
    "discord.exe": "entertainment",
    "explorer.exe": "neutral",
    "notepad.exe": "neutral",
    "calculatorapp.exe": "neutral",
    "calc.exe": "neutral",
    "systemsettings.exe": "neutral",
    "chrome.exe": "neutral",
    "msedge.exe": "neutral",
    "brave.exe": "neutral",
    "firefox.exe": "neutral",
    "infinity.exe": "neutral",
}

_DEFAULT_DOMAIN_CATEGORIES: dict[str, ActivityCategory] = {
    "github.com": "productive",
    "gitlab.com": "productive",
    "bitbucket.org": "productive",
    "stackoverflow.com": "productive",
    "stackexchange.com": "productive",
    "leetcode.com": "productive",
    "hackerrank.com": "productive",
    "codeforces.com": "productive",
    "localhost": "productive",
    "127.0.0.1": "productive",
    "mail.google.com": "productive",
    "calendar.google.com": "productive",
    "docs.google.com": "productive",
    "drive.google.com": "productive",
    "linear.app": "productive",
    "figma.com": "productive",
    "notion.so": "productive",
    "supabase.com": "productive",
    "developer.mozilla.org": "learning",
    "docs.python.org": "learning",
    "learn.microsoft.com": "learning",
    "coursera.org": "learning",
    "udemy.com": "learning",
    "edx.org": "learning",
    "khanacademy.org": "learning",
    "freecodecamp.org": "learning",
    "geeksforgeeks.org": "learning",
    "neetcode.io": "learning",
    "arxiv.org": "learning",
    "scholar.google.com": "learning",
    "wikipedia.org": "learning",
    "youtube.com": "entertainment",
    "youtu.be": "entertainment",
    "netflix.com": "entertainment",
    "twitch.tv": "entertainment",
    "primevideo.com": "entertainment",
    "hotstar.com": "entertainment",
    "spotify.com": "entertainment",
    "reddit.com": "entertainment",
    "instagram.com": "entertainment",
    "x.com": "entertainment",
    "twitter.com": "entertainment",
    "tiktok.com": "entertainment",
    "discord.com": "entertainment",
}


def normalize_domain(raw: str) -> str:
    """Extract and normalize a hostname without scheme, port, path, or query."""
    candidate = raw.strip().lower()
    if not candidate:
        return ""
    if "://" in candidate:
        parsed = urlparse(candidate)
        if parsed.scheme not in {"http", "https"}:
            return ""
        candidate = (parsed.hostname or "").strip().lower()
    else:
        candidate = candidate.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        if ":" in candidate:
            candidate = candidate.split(":", 1)[0]

    candidate = candidate.strip(".")
    if candidate.startswith("www.") and len(candidate) > 4:
        candidate = candidate[4:]
    if len(candidate) > 253 or not _HOST_RE.match(candidate):
        return ""
    return candidate


def _iter_domain_candidates(domain: str) -> list[str]:
    parts = domain.split(".")
    return [".".join(parts[i:]) for i in range(len(parts))]


class ActivityClassifier:
    """Classifies apps and website domains using user rules, AppStore, and defaults."""

    def __init__(self, app_store: AppStore, repository: ActivityRepository) -> None:
        self._app_store = app_store
        self._repository = repository
        self._lock = threading.Lock()
        self._rules: dict[tuple[RuleKind, str], ActivityCategory] = {}
        self.reload_rules()

    def reload_rules(self) -> None:
        rules = self._repository.list_rules()
        mapping: dict[tuple[RuleKind, str], ActivityCategory] = {
            (rule.kind, rule.pattern): rule.category for rule in rules
        }
        with self._lock:
            self._rules = mapping

    def classify(
        self,
        kind: ActivityKind,
        identifier: str,
        *,
        subject: str = "",
    ) -> ActivityCategory:
        if kind == "manual":
            return "neutral"

        if kind == "website":
            domain = normalize_domain(identifier)
            if not domain:
                return "unknown"
            with self._lock:
                rules = dict(self._rules)
            for candidate in _iter_domain_candidates(domain):
                hit = rules.get(("domain", candidate))
                if hit is not None:
                    return hit
            for candidate in _iter_domain_candidates(domain):
                default_hit = _DEFAULT_DOMAIN_CATEGORIES.get(candidate)
                if default_hit is not None:
                    return default_hit
            return "unknown"

        exe_key = identifier.strip().lower()
        stem = exe_key[:-4] if exe_key.endswith(".exe") else exe_key
        with self._lock:
            rules = dict(self._rules)
        for key in (exe_key, stem):
            if key and ("app", key) in rules:
                return rules[("app", key)]

        # Reuse categories configured by the user in apps.toml / default_apps.toml.
        for record in self._app_store.list_records():
            if record.launch_type == "exe" and record.target:
                target_name = PureWindowsPath(record.target).name.lower()
                if target_name and target_name == exe_key:
                    return record.category  # type: ignore[return-value]
        for query in (subject, stem):
            if query:
                entry = self._app_store.resolve(query)
                if entry is not None and entry.category != "unknown":
                    return entry.category  # type: ignore[return-value]

        if exe_key in _DEFAULT_APP_CATEGORIES:
            return _DEFAULT_APP_CATEGORIES[exe_key]
        return "unknown"
