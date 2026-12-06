"""Deterministic rule-based command router for Phase 1 offline commands."""

from __future__ import annotations

import re
from collections.abc import Sequence

from infinity.core.intents import Intent

_WAKE_PREFIXES = (
    "hey infinity",
    "ok infinity",
    "okay infinity",
    "hi infinity",
    "a infinity",
    "ay infinity",
    "eh infinity",
    "oh infinity",
    "infinity",
)

_WAKE_GREETING_LEADINS = (
    "a",
    "ay",
    "eh",
    "oh",
)

_BARE_GREETINGS = frozenset(
    {
        "hey",
        "hi",
        "a",
        "ay",
        "eh",
        "oh",
        "ok",
        "okay",
        "um",
        "uh",
        "hmm",
    }
)

_FILLER_PREFIXES = (
    "um",
    "uh",
    "hmm",
    "well",
    "so",
    "actually",
    "just",
)

_POLITE_PREFIXES = (
    "please",
    "can you please",
    "could you please",
    "would you please",
    "will you please",
    "can you",
    "could you",
    "would you",
    "will you",
    "i want you to",
    "i need you to",
    "go ahead and",
)

_POLITE_SUFFIXES = (
    "please",
    "for me",
    "right now",
    "now",
    "thanks",
    "thank you",
)

_OPEN_APP_RE = re.compile(
    r"^(?:open(?:\s+up)?|launch|start(?:\s+up)?|run|bring\s+up|switch\s+to)\s+(?P<app>.+)$"
)
_TIME_RE = re.compile(
    r"^(?:what is the (?:current )?time|what time (?:is it|it is)|"
    r"tell (?:me )?(?:the |what )?time(?: (?:is it|it is))?|"
    r"do you know the time|current time|time)$"
)
_DATE_RE = re.compile(
    r"^(?:what is the (?:current )?date(?: today)?|what is todays date|todays date|"
    r"what date (?:is it|it is)(?: today)?|"
    r"what day (?:is it|it is|is today)(?: today)?|what is today|"
    r"tell (?:me )?(?:the |todays )?date|current date|date(?: today)?)$"
)
_PAUSE_RE = re.compile(r"^(?:stop listening|pause listening|pause|mute|go to sleep|sleep)$")
_HELP_RE = re.compile(r"^(?:help|help me|what can you do|list commands|show commands)$")
_SHUTDOWN_RE = re.compile(r"^(?:exit|quit|shut down|shutdown|goodbye|bye|turn off)$")


def _clean_text(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("\u2019", "'").replace("\u2018", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = re.sub(r"\bwhat's\b", "what is", cleaned)
    cleaned = re.sub(r"\btoday's\b", "todays", cleaned)
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_wake_command(
    text: str,
    wake_phrases: Sequence[str] = _WAKE_PREFIXES,
) -> tuple[bool, str]:
    """Check if text starts with a wake phrase and return (matched, remainder).

    Allows leading filler words and soft-H greeting variants (e.g., "A Infinity",
    "um, hey infinity, open notepad") while enforcing word boundaries so words
    like "infinities" do not false-trigger.
    """
    cleaned = _clean_text(text)
    if not cleaned:
        return False, ""

    # Allow optional leading filler words or soft-H greeting variants before the wake phrase.
    leadins = _FILLER_PREFIXES + _WAKE_GREETING_LEADINS
    changed = True
    while changed and cleaned:
        changed = False
        for filler in leadins:
            if cleaned.startswith(filler + " "):
                cleaned = cleaned[len(filler) + 1 :].strip()
                changed = True
                break

    normalized_phrases = sorted(
        {_clean_text(p) for p in wake_phrases if _clean_text(p)},
        key=len,
        reverse=True,
    )
    for phrase in normalized_phrases:
        if cleaned == phrase:
            return True, ""
        if cleaned.startswith(phrase + " "):
            return True, cleaned[len(phrase) + 1 :].strip()

    return False, ""


def is_stray_wake_or_greeting(
    text: str,
    wake_phrases: Sequence[str] = _WAKE_PREFIXES,
) -> bool:
    """Return True if text is only a bare greeting or repeated wake word with no command."""
    cleaned = _clean_text(text)
    if not cleaned or cleaned in _BARE_GREETINGS:
        return True
    matched, command = extract_wake_command(cleaned, wake_phrases)
    return matched and not command


def _normalize(text: str) -> str:
    cleaned = _clean_text(text)

    # Strip leading wake phrases, conversational fillers, and politeness markers iteratively.
    leading_prefixes = _WAKE_PREFIXES + _FILLER_PREFIXES + _POLITE_PREFIXES
    changed = True
    while changed and cleaned:
        changed = False
        for prefix in leading_prefixes:
            if cleaned == prefix:
                cleaned = ""
                changed = True
                break
            if cleaned.startswith(prefix + " "):
                cleaned = cleaned[len(prefix) + 1 :].strip()
                changed = True
                break

    changed = True
    while changed and cleaned:
        changed = False
        for suffix in _POLITE_SUFFIXES:
            if cleaned.endswith(" " + suffix):
                cleaned = cleaned[: -(len(suffix) + 1)].strip()
                changed = True
                break

    return cleaned


def _clean_app_name(raw_app: str) -> str:
    app = raw_app.strip()
    app = re.sub(r"^(?:the|my)\s+", "", app)
    app = re.sub(r"\s+(?:app|application|program|editor)$", "", app)
    return app.strip()


class CommandRouter:
    """Parse normalized natural-language text into deterministic Intents."""

    def route(self, text: str) -> Intent:
        """Classify a text command into an Intent with extracted slots."""
        normalized = _normalize(text)
        if not normalized:
            return Intent(name="empty", raw_text=text)

        if _TIME_RE.match(normalized):
            return Intent(name="get_time", raw_text=text)

        if _DATE_RE.match(normalized):
            return Intent(name="get_date", raw_text=text)

        if _PAUSE_RE.match(normalized):
            return Intent(name="pause_listening", raw_text=text)

        if _HELP_RE.match(normalized):
            return Intent(name="help", raw_text=text)

        if _SHUTDOWN_RE.match(normalized):
            return Intent(name="shutdown", raw_text=text)

        match = _OPEN_APP_RE.match(normalized)
        if match:
            app_name = _clean_app_name(match.group("app"))
            if app_name:
                return Intent(name="open_app", slots={"app": app_name}, raw_text=text)

        return Intent(name="unknown", raw_text=text)
