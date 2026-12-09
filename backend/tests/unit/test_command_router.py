"""Unit tests for the deterministic CommandRouter."""

from __future__ import annotations

import pytest

from infinity.core.command_router import (
    CommandRouter,
    extract_wake_command,
    is_stray_wake_or_greeting,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("utterance", "expected_intent", "expected_slots"),
    [
        ("Open Notepad.", "open_app", {"app": "notepad"}),
        ("Hey Infinity, open Notepad!", "open_app", {"app": "notepad"}),
        ("hey infinity please open VS Code", "open_app", {"app": "vs code"}),
        ("launch the calculator app", "open_app", {"app": "calculator"}),
        ("start my browser", "open_app", {"app": "browser"}),
        ("run file explorer please", "open_app", {"app": "file explorer"}),
        ("can you open settings for me?", "open_app", {"app": "settings"}),
        ("Could you please launch Chrome", "open_app", {"app": "chrome"}),
        ("would you open the edge application", "open_app", {"app": "edge"}),
        ("Infinity, open visual studio code.", "open_app", {"app": "visual studio code"}),
        ("ok infinity start calc", "open_app", {"app": "calc"}),
        ("um open up Chrome right now", "open_app", {"app": "chrome"}),
        ("hey infinity bring up vs code please", "open_app", {"app": "vs code"}),
        ("switch to calculator", "open_app", {"app": "calculator"}),
        ("what time is it", "get_time", {}),
        ("What time it is?", "get_time", {}),
        ("Can you tell the time?", "get_time", {}),
        ("what is the current time right now", "get_time", {}),
        ("tell me what time it is", "get_time", {}),
        ("What's the time?", "get_time", {}),
        ("What\u2019s the time please", "get_time", {}),
        ("Hey Infinity, tell me the time.", "get_time", {}),
        ("A Infinity, what time it is?", "get_time", {}),
        ("current time", "get_time", {}),
        ("time", "get_time", {}),
        ("what is the date", "get_date", {}),
        ("what is the date today", "get_date", {}),
        ("what day is today", "get_date", {}),
        ("what day it is", "get_date", {}),
        ("what date it is", "get_date", {}),
        ("can you tell the date", "get_date", {}),
        ("What's today's date?", "get_date", {}),
        ("what day is it", "get_date", {}),
        ("what is today", "get_date", {}),
        ("tell me the date", "get_date", {}),
        ("date", "get_date", {}),
        ("stop listening", "pause_listening", {}),
        ("pause", "pause_listening", {}),
        ("mute", "pause_listening", {}),
        ("Hey Infinity, pause listening.", "pause_listening", {}),
        ("go to sleep", "pause_listening", {}),
        ("help", "help", {}),
        ("what can you do?", "help", {}),
        ("exit", "shutdown", {}),
        ("quit", "shutdown", {}),
        ("shut down", "shutdown", {}),
        ("goodbye", "shutdown", {}),
        ("tell me a joke about quantum physics", "unknown", {}),
        ("book a flight to Tokyo", "unknown", {}),
        ("   ", "empty", {}),
        ("Hey Infinity", "empty", {}),
    ],
)
def test_command_router_phrasings(
    utterance: str,
    expected_intent: str,
    expected_slots: dict[str, str],
) -> None:
    router = CommandRouter()
    intent = router.route(utterance)
    assert intent.name == expected_intent
    assert intent.slots == expected_slots
    assert intent.raw_text == utterance


@pytest.mark.parametrize(
    ("utterance", "expected_matched", "expected_command"),
    [
        ("Hey Infinity, open Notepad!", True, "open notepad"),
        ("Infinity, what time is it?", True, "what time is it"),
        ("Um, hey Infinity, open Chrome", True, "open chrome"),
        ("Hey Infinity.", True, ""),
        ("A Infinity.", True, ""),
        ("A infinity, can you tell the time?", True, "can you tell the time"),
        ("Eh Infinity, open Chrome", True, "open chrome"),
        ("Infinity!", True, ""),
        ("open Notepad", False, ""),
        ("a car parked outside", False, ""),
        ("Infinities are mathematical concepts", False, ""),
        ("   ", False, ""),
    ],
)
def test_extract_wake_command(
    utterance: str,
    expected_matched: bool,
    expected_command: str,
) -> None:
    matched, command = extract_wake_command(utterance)
    assert matched is expected_matched
    assert command == expected_command


def test_is_stray_wake_or_greeting() -> None:
    assert is_stray_wake_or_greeting("Hey.") is True
    assert is_stray_wake_or_greeting("A Infinity.") is True
    assert is_stray_wake_or_greeting("Hey Infinity") is True
    assert is_stray_wake_or_greeting("what time it is") is False
    assert is_stray_wake_or_greeting("Hey Infinity, open Chrome") is False


@pytest.mark.parametrize(
    ("utterance", "expected_title"),
    [
        ("add daily task drink water", "drink water"),
        ("create a daily task to review flashcards", "review flashcards"),
        ("remind me daily to stretch", "stretch"),
        ("remind me every day to check placements", "check placements"),
        ("add task read 20 pages every day", "read 20 pages"),
    ],
)
def test_route_daily_task_creation(utterance: str, expected_title: str) -> None:
    router = CommandRouter()
    intent = router.route(utterance)
    assert intent.name == "create_task"
    assert intent.slots["title"] == expected_title
    assert intent.slots["recurrence"] == "daily"
