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

_RUN_WORKFLOW_RE = re.compile(
    r"^(?:(?:run|start|launch|execute|open)\s+(?:the\s+|my\s+)?(?P<wf_before>.+?)\s+"
    r"(?:workflow|workspace)|"
    r"(?:run|start|launch|execute)\s+(?:the\s+|my\s+)?(?:workflow|workspace)\s+(?P<wf_after>.+))$"
)
_OPEN_GMAIL_INDEX_RE = re.compile(
    r"^(?:open|launch|check)\s+(?:my\s+)?(?:gmail|email|mail)(?:\s+account)?\s+(?P<idx>\d+)$"
)
_OPEN_GMAIL_ALIAS_RE = re.compile(
    r"^(?:open|launch|check)\s+(?:my\s+)?(?:(?P<alias>.+?)\s+)?"
    r"(?:gmail|email|mail|inbox)(?:\s+account)?$"
)
_OPEN_PROFILE_RE = re.compile(
    r"^(?:open(?:\s+up)?|launch|start(?:\s+up)?|switch\s+to)\s+(?:the\s+|my\s+)?"
    r"(?:(?:(?P<browser_pre>chrome|edge)\s+profile\s+(?P<name_after>.+))|"
    r"(?:(?P<name_before>.+?)\s+(?:(?P<browser_mid>chrome|edge)\s+)?profile)|"
    r"(?:(?P<name_browser>.+?)\s+(?P<browser_end>chrome|edge)))$"
)
_OPEN_WEBSITE_RE = re.compile(
    r"^(?:open|launch|go\s+to|visit)\s+(?:the\s+|my\s+)?(?P<site>.+?)\s+(?:website|site)$"
)
_OPEN_FOLDER_RE = re.compile(
    r"^(?:open\s+(?:the\s+|my\s+)?(?:folder|directory)\s+(?P<folder_after>.+)|"
    r"open\s+(?:the\s+|my\s+)?(?P<folder_before>.+?)\s+(?:folder|directory)|"
    r"open\s+(?:the\s+|my\s+)?(?P<builtin>downloads|documents|desktop|pictures|music|videos))$"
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
_CREATE_DAILY_TASK_RE = re.compile(
    r"^(?:(?:add|create|new)\s+(?:a\s+)?daily\s+task(?:\s+to)?\s+(?P<title>.+)|"
    r"(?:add|create|new)\s+(?:a\s+)?task\s+(?:every\s*day|everyday|daily)(?:\s+to)?\s+(?P<title_after>.+)|"
    r"remind\s+me\s+(?:daily|every\s*day|everyday)\s+to\s+(?P<remind>.+)|"
    r"(?:(?:add|create|new)\s+(?:a\s+)?task(?:\s+to)?|remind\s+me\s+to)\s+(?P<title_end>.+?)\s+(?:every\s*day|everyday))$"
)
_CREATE_TASK_RE = re.compile(
    r"^(?:(?:add|create|new)\s+(?:a\s+)?task(?:\s+to)?\s+(?P<title>.+)|"
    r"remind\s+me\s+to\s+(?P<remind>.+))$"
)
_LIST_TASKS_RE = re.compile(
    r"^(?:(?:list|show|view|check)\s+(?:all\s+|my\s+)?(?:(?P<pending>pending|open|active)\s+)?tasks|"
    r"what\s+are\s+my\s+(?:(?P<pending2>pending|open|active)\s+)?tasks|"
    r"my\s+tasks)$"
)
_COMPLETE_TASK_RE = re.compile(
    r"^(?:(?:complete|finish)\s+(?:the\s+)?task\s+(?P<task>.+)|"
    r"mark\s+(?:the\s+task\s+)?(?P<mark_task>.+?)\s+(?:as\s+)?(?:done|complete|completed|finished))$"
)
_DELETE_TASK_RE = re.compile(r"^(?:delete|remove)\s+(?:the\s+)?task\s+(?P<task>.+)$")
_PAUSE_MONITORING_RE = re.compile(
    r"^(?:pause|stop)\s+(?:activity\s+)?monitoring(?:\s+for\s+(?P<minutes>\d+)\s+(?:min|mins|minute|minutes))?$"
)
_RESUME_MONITORING_RE = re.compile(r"^(?:resume|start|unpause)\s+(?:activity\s+)?monitoring$")
_ACTIVITY_SUMMARY_RE = re.compile(
    r"^(?:(?:show|view|check|get)\s+(?:my\s+)?activity(?:\s+summary)?|"
    r"activity\s+summary|how\s+productive\s+(?:was\s+i|am\s+i)(?:\s+today)?)$"
)
_LOG_MANUAL_ACTIVITY_RE = re.compile(
    r"^log\s+(?:a\s+)?(?P<minutes>\d+)\s+(?:min|mins|minute|minutes)\s+"
    r"(?:of\s+)?(?P<title>.+?)(?:\s+as\s+(?P<category>productive|learning|entertainment|neutral|break))?$"
)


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

        daily_task_match = _CREATE_DAILY_TASK_RE.match(normalized)
        if daily_task_match:
            title = (
                daily_task_match.group("title")
                or daily_task_match.group("title_after")
                or daily_task_match.group("remind")
                or daily_task_match.group("title_end")
                or ""
            ).strip()
            if title:
                return Intent(
                    name="create_task",
                    slots={"title": title, "recurrence": "daily"},
                    raw_text=text,
                )

        create_task_match = _CREATE_TASK_RE.match(normalized)
        if create_task_match:
            title = (
                create_task_match.group("title") or create_task_match.group("remind") or ""
            ).strip()
            if title:
                return Intent(name="create_task", slots={"title": title}, raw_text=text)

        list_tasks_match = _LIST_TASKS_RE.match(normalized)
        if list_tasks_match:
            pending_only = bool(
                list_tasks_match.group("pending") or list_tasks_match.group("pending2")
            )
            slots = {"pending_only": "true"} if pending_only else {}
            return Intent(name="list_tasks", slots=slots, raw_text=text)

        complete_match = _COMPLETE_TASK_RE.match(normalized)
        if complete_match:
            target = (
                complete_match.group("task") or complete_match.group("mark_task") or ""
            ).strip()
            if target:
                return Intent(name="complete_task", slots={"task": target}, raw_text=text)

        delete_match = _DELETE_TASK_RE.match(normalized)
        if delete_match:
            target = delete_match.group("task").strip()
            if target:
                return Intent(name="delete_task", slots={"task": target}, raw_text=text)

        pause_mon_match = _PAUSE_MONITORING_RE.match(normalized)
        if pause_mon_match:
            mins = pause_mon_match.group("minutes")
            slots = {"minutes": mins} if mins else {}
            return Intent(name="pause_monitoring", slots=slots, raw_text=text)

        if _RESUME_MONITORING_RE.match(normalized):
            return Intent(name="resume_monitoring", raw_text=text)

        if _ACTIVITY_SUMMARY_RE.match(normalized):
            return Intent(name="activity_summary", raw_text=text)

        log_act_match = _LOG_MANUAL_ACTIVITY_RE.match(normalized)
        if log_act_match:
            title = (log_act_match.group("title") or "").strip()
            minutes = log_act_match.group("minutes") or ""
            cat = (log_act_match.group("category") or "").strip()
            if not cat and title == "break":
                cat = "break"
            if title and minutes:
                slots = {"title": title, "minutes": minutes}
                if cat:
                    slots["category"] = cat
                return Intent(name="log_manual_activity", slots=slots, raw_text=text)

        wf_match = _RUN_WORKFLOW_RE.match(normalized)
        if wf_match:
            wf_name = (wf_match.group("wf_before") or wf_match.group("wf_after") or "").strip()
            if wf_name:
                return Intent(name="run_workflow", slots={"workflow": wf_name}, raw_text=text)

        gmail_idx = _OPEN_GMAIL_INDEX_RE.match(normalized)
        if gmail_idx:
            return Intent(
                name="open_gmail",
                slots={"account_index": gmail_idx.group("idx")},
                raw_text=text,
            )

        gmail_alias = _OPEN_GMAIL_ALIAS_RE.match(normalized)
        if gmail_alias:
            alias = (gmail_alias.group("alias") or "").strip()
            slots = {"shortcut": alias} if alias else {}
            return Intent(name="open_gmail", slots=slots, raw_text=text)

        profile_match = _OPEN_PROFILE_RE.match(normalized)
        if profile_match:
            prof_name = (
                profile_match.group("name_after")
                or profile_match.group("name_before")
                or profile_match.group("name_browser")
                or ""
            ).strip()
            browser = (
                profile_match.group("browser_pre")
                or profile_match.group("browser_mid")
                or profile_match.group("browser_end")
                or ""
            ).strip()
            # Keep "open google chrome", "open microsoft edge", and "open up chrome" as apps.
            if prof_name and prof_name not in {"google", "microsoft", "up"}:
                p_slots = {"query": prof_name}
                if browser:
                    p_slots["browser"] = browser
                return Intent(name="open_profile", slots=p_slots, raw_text=text)

        website_match = _OPEN_WEBSITE_RE.match(normalized)
        if website_match:
            site = website_match.group("site").strip()
            if site:
                return Intent(name="open_website", slots={"query": site}, raw_text=text)

        folder_match = _OPEN_FOLDER_RE.match(normalized)
        if folder_match:
            folder_target = (
                folder_match.group("folder_after")
                or folder_match.group("folder_before")
                or folder_match.group("builtin")
                or ""
            ).strip()
            if folder_target:
                return Intent(name="open_folder", slots={"path": folder_target}, raw_text=text)

        match = _OPEN_APP_RE.match(normalized)
        if match:
            app_name = _clean_app_name(match.group("app"))
            if app_name:
                return Intent(name="open_app", slots={"app": app_name}, raw_text=text)

        return Intent(name="unknown", raw_text=text)
