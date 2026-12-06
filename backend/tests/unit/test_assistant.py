"""Unit tests for the transport-agnostic Assistant orchestrator."""

from __future__ import annotations

from datetime import datetime

import pytest

from infinity.automation.app_controller import AppController, LaunchResult
from infinity.automation.app_registry import AppEntry, AppRegistry
from infinity.core.assistant import Assistant
from infinity.core.command_router import CommandRouter
from infinity.core.events import COMMAND_COMPLETED, COMMAND_RECEIVED, EventBus
from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.app_tools import OpenApplicationTool
from infinity.core.tools.system_tools import GetDateTool, GetTimeTool

pytestmark = pytest.mark.unit


class _StubController(AppController):
    def __init__(self) -> None:
        super().__init__()
        self.launched: list[str] = []

    def launch(self, entry: AppEntry) -> LaunchResult:
        self.launched.append(entry.name)
        return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=42)


def _build_test_assistant() -> tuple[Assistant, _StubController, list[str]]:
    events = EventBus()
    seen_events: list[str] = []
    events.subscribe(COMMAND_RECEIVED, lambda e, _: seen_events.append(e))
    events.subscribe(COMMAND_COMPLETED, lambda e, _: seen_events.append(e))

    app_reg = AppRegistry([AppEntry(name="Notepad", launch_type="exe", target="notepad.exe")])
    controller = _StubController()

    registry = ToolRegistry()
    fixed = datetime(2026, 12, 6, 10, 30)
    registry.register(GetTimeTool(now=lambda: fixed))
    registry.register(GetDateTool(now=lambda: fixed))
    registry.register(OpenApplicationTool(app_reg, controller))

    return Assistant(CommandRouter(), registry, events), controller, seen_events


def test_assistant_handles_all_phase1_intents() -> None:
    assistant, controller, seen_events = _build_test_assistant()

    r_open = assistant.handle_text("Hey Infinity, open Notepad.")
    assert r_open.success is True
    assert r_open.message == "Opened Notepad."
    assert controller.launched == ["Notepad"]

    r_missing = assistant.handle_text("open Photoshop")
    assert r_missing.success is False
    assert "couldn't find" in r_missing.message

    assert "10:30 AM" in assistant.handle_text("what time is it").message
    assert "December 6" in assistant.handle_text("what's the date").message
    assert assistant.handle_text("help").success is True
    assert assistant.handle_text("pause listening").control == "pause"
    assert assistant.handle_text("exit").control == "shutdown"
    assert assistant.handle_text("   ").intent == "empty"
    assert assistant.handle_text("fly to mars").intent == "unknown"

    assert COMMAND_RECEIVED in seen_events
    assert COMMAND_COMPLETED in seen_events
