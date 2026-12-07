"""Chrome/Edge profile discovery and safe non-shell browser & Gmail launching."""

from __future__ import annotations

import difflib
import json
import logging
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import psutil
from pydantic import BaseModel

logger = logging.getLogger("infinity.automation.browser_controller")

BrowserKind = Literal["chrome", "edge"]

_DETACHED_FLAGS: int = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
)

_BROWSER_EXE_CANDIDATES: dict[BrowserKind, tuple[str, ...]] = {
    "chrome": (
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
        r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        "chrome.exe",
    ),
    "edge": (
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
        r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
        r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe",
        "msedge.exe",
    ),
}

_LOCAL_STATE_RELPATHS: dict[BrowserKind, Path] = {
    "chrome": Path("Google") / "Chrome" / "User Data" / "Local State",
    "edge": Path("Microsoft") / "Edge" / "User Data" / "Local State",
}


class BrowserProfile(BaseModel):
    """Discovered local Chromium browser profile."""

    browser: BrowserKind
    directory: str
    display_name: str
    email: str | None = None


class BrowserLaunchResult(BaseModel):
    """Outcome of launching a browser profile, URL list, or Gmail account."""

    success: bool
    message: str
    browser: BrowserKind
    profile_directory: str | None = None
    urls: list[str] = []
    pid: int | None = None


_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def validate_http_url(raw_url: str) -> str:
    """Validate that a URL uses http:// or https:// with a valid host."""
    url = raw_url.strip()
    if not url:
        raise ValueError("URL must not be empty.")
    if _SCHEME_RE.match(url):
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(
                f"Unsupported or invalid URL '{raw_url}'. Only http/https are allowed."
            )
        return url
    url = f"https://{url}"
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Unsupported or invalid URL '{raw_url}'. Only http/https are allowed.")
    return url


def build_gmail_url(account_index: int) -> str:
    """Build a direct Gmail web URL for a specific signed-in account slot."""
    if not 0 <= account_index <= 20:
        raise ValueError("Gmail account index must be between 0 and 20.")
    return f"https://mail.google.com/mail/u/{account_index}/"


def discover_browser_profiles(local_app_data: Path | None = None) -> list[BrowserProfile]:
    """Read Chrome and Edge Local State JSON files (read-only) to list local profiles."""
    base = local_app_data
    if base is None:
        raw_local = os.environ.get("LOCALAPPDATA")
        base = Path(raw_local) if raw_local else Path.home() / "AppData" / "Local"

    profiles: list[BrowserProfile] = []
    for browser, rel_path in _LOCAL_STATE_RELPATHS.items():
        state_file = base / rel_path
        if not state_file.is_file():
            continue
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.debug("Skipping unreadable browser Local State: %s", state_file, exc_info=True)
            continue

        info_cache = data.get("profile", {}).get("info_cache", {})
        if not isinstance(info_cache, dict):
            continue

        for directory, meta in sorted(info_cache.items()):
            if not isinstance(meta, dict):
                continue
            display_name = str(meta.get("name") or directory).strip() or str(directory)
            raw_email = str(meta.get("user_name") or "").strip()
            profiles.append(
                BrowserProfile(
                    browser=browser,
                    directory=str(directory),
                    display_name=display_name,
                    email=raw_email or None,
                )
            )
    return profiles


_EMAIL_HINT_WORDS = frozenset({"email", "mail", "gmail", "inbox"})
_PROFILE_NOISE_WORDS = frozenset(
    {"profile", "chrome", "edge", "browser", "google", "microsoft", "account", "my", "the"}
)


def _norm_profile_key(value: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", value.strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def profile_implies_email(profile: BrowserProfile) -> bool:
    """Return True when the Chrome/Edge profile's display name explicitly indicates email."""
    tokens = set(_norm_profile_key(profile.display_name).split())
    return bool(tokens & _EMAIL_HINT_WORDS)


def resolve_browser_profile(
    query: str,
    profiles: list[BrowserProfile] | None = None,
    *,
    browser: BrowserKind | None = None,
) -> BrowserProfile | None:
    """Resolve a spoken/typed profile name dynamically against live Chrome/Edge profiles."""
    candidates = profiles if profiles is not None else discover_browser_profiles()
    if browser is not None:
        candidates = [p for p in candidates if p.browser == browser]
    if not candidates:
        return None

    raw_key = _norm_profile_key(query)
    if not raw_key:
        return None

    stripped_tokens = [
        tok for tok in raw_key.split() if tok not in _PROFILE_NOISE_WORDS | _EMAIL_HINT_WORDS
    ]
    stripped_key = " ".join(stripped_tokens)
    search_keys = [k for k in (raw_key, stripped_key) if k]

    # 1. Exact match on display_name, stripped display_name, directory, email, or email local-part.
    exact_map: dict[str, BrowserProfile] = {}
    for prof in candidates:
        name_norm = _norm_profile_key(prof.display_name)
        name_stripped = " ".join(
            tok for tok in name_norm.split() if tok not in _PROFILE_NOISE_WORDS | _EMAIL_HINT_WORDS
        )
        email_local = (
            _norm_profile_key(prof.email.split("@", 1)[0])
            if prof.email and "@" in prof.email
            else ""
        )
        for alias in (
            name_norm,
            name_stripped,
            _norm_profile_key(prof.directory),
            _norm_profile_key(prof.email or ""),
            email_local,
        ):
            if alias and alias not in exact_map:
                exact_map[alias] = prof

    for key in search_keys:
        hit = exact_map.get(key)
        if hit is not None:
            return hit

    # 2. Unambiguous whole-token match (e.g. "professional" -> "Professional Email").
    for key in search_keys:
        q_tokens = set(key.split())
        if not q_tokens:
            continue
        matched_profiles = [
            prof
            for prof in candidates
            if q_tokens.issubset(set(_norm_profile_key(prof.display_name).split()))
        ]
        if len(matched_profiles) == 1:
            return matched_profiles[0]

    # 3. Fuzzy match against display names.
    for key in search_keys:
        matches = difflib.get_close_matches(key, list(exact_map.keys()), n=1, cutoff=0.76)
        if matches:
            return exact_map[matches[0]]
    return None


def _default_process_exists(exe_name: str) -> bool:
    target = exe_name.lower()
    for proc in psutil.process_iter(["name"]):
        try:
            name = proc.info.get("name")
            if isinstance(name, str) and name.lower() == target:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


class BrowserController:
    """Launches Chrome/Edge with --profile-directory and validated http/https URLs."""

    def __init__(
        self,
        *,
        popen: Callable[..., Any] = subprocess.Popen,
        which: Callable[[str], str | None] = shutil.which,
        file_exists: Callable[[Path], bool] | None = None,
        process_exists: Callable[[str], bool] = _default_process_exists,
        wait_s: float = 0.8,
    ) -> None:
        self._popen = popen
        self._which = which
        self._file_exists = file_exists if file_exists is not None else Path.is_file
        self._process_exists = process_exists
        self._wait_s = wait_s

    def resolve_executable(self, browser: BrowserKind) -> str | None:
        """Locate the installed browser executable on Windows."""
        for raw_candidate in _BROWSER_EXE_CANDIDATES[browser]:
            expanded = os.path.expandvars(raw_candidate)
            path = Path(expanded)
            if path.is_absolute():
                if self._file_exists(path):
                    return str(path)
            else:
                found = self._which(expanded)
                if found is not None:
                    return found
        return None

    def open_profile(
        self,
        browser: BrowserKind = "chrome",
        *,
        profile_directory: str | None = None,
        urls: list[str] | None = None,
    ) -> BrowserLaunchResult:
        """Launch a browser profile and optional http/https URLs without shell interpolation."""
        exe = self.resolve_executable(browser)
        if exe is None:
            label = "Google Chrome" if browser == "chrome" else "Microsoft Edge"
            return BrowserLaunchResult(
                success=False,
                message=f"Could not find {label} installed on this machine.",
                browser=browser,
                profile_directory=profile_directory,
            )

        validated_urls: list[str] = []
        for raw in urls or []:
            try:
                validated_urls.append(validate_http_url(raw))
            except ValueError as exc:
                return BrowserLaunchResult(
                    success=False,
                    message=str(exc),
                    browser=browser,
                    profile_directory=profile_directory,
                )

        argv = [exe]
        if profile_directory and profile_directory.strip():
            argv.append(f"--profile-directory={profile_directory.strip()}")
        argv.extend(validated_urls)

        try:
            proc = self._popen(argv, close_fds=True, creationflags=_DETACHED_FLAGS)
        except OSError as exc:
            logger.warning("Browser launch failed (%s): %s", exe, exc)
            return BrowserLaunchResult(
                success=False,
                message=f"Failed to launch {browser}: {exc}",
                browser=browser,
                profile_directory=profile_directory,
                urls=validated_urls,
            )

        pid = getattr(proc, "pid", None)
        verified = True
        try:
            exit_code = proc.wait(timeout=self._wait_s)
            if exit_code != 0 and not self._process_exists(Path(exe).name):
                verified = False
        except subprocess.TimeoutExpired:
            verified = True

        if not verified:
            return BrowserLaunchResult(
                success=False,
                message=f"{browser.title()} exited immediately without staying open.",
                browser=browser,
                profile_directory=profile_directory,
                urls=validated_urls,
                pid=pid,
            )

        label = "Chrome" if browser == "chrome" else "Edge"
        profile_part = f" ({profile_directory})" if profile_directory else ""
        url_part = f" with {len(validated_urls)} tab(s)" if validated_urls else ""
        return BrowserLaunchResult(
            success=True,
            message=f"Opened {label}{profile_part}{url_part}.",
            browser=browser,
            profile_directory=profile_directory,
            urls=validated_urls,
            pid=pid,
        )

    def open_gmail(
        self,
        *,
        account_index: int = 0,
        browser: BrowserKind = "chrome",
        profile_directory: str | None = None,
    ) -> BrowserLaunchResult:
        """Open a specific Gmail account index in the requested browser profile."""
        url = build_gmail_url(account_index)
        result = self.open_profile(browser, profile_directory=profile_directory, urls=[url])
        if result.success:
            profile_part = f" ({profile_directory})" if profile_directory else ""
            return result.model_copy(
                update={"message": f"Opened Gmail account {account_index}{profile_part}."}
            )
        return result
