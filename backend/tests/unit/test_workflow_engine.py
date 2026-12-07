"""Unit tests for AutomationStore, WorkflowStore, WorkflowEngine, and Phase 3 CommandRouter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from infinity.automation.automation_store import AutomationStore
from infinity.automation.workflow_engine import (
    OpenAppStep,
    OpenFolderStep,
    WaitStep,
    WorkflowDefinition,
    WorkflowEngine,
    WorkflowStore,
)
from infinity.core.command_router import CommandRouter
from infinity.core.events import (
    WORKFLOW_COMPLETED,
    WORKFLOW_STARTED,
    WORKFLOW_STEP_COMPLETED,
    EventBus,
)
from infinity.core.tool_registry import Tool, ToolRegistry, ToolResult

pytestmark = pytest.mark.unit


class _DummyParams(BaseModel):
    app_name: str = ""
    path: str = ""


class _StubTool(Tool):
    params_model = _DummyParams

    def __init__(self, name: str, *, succeed: bool = True) -> None:
        self.name = name
        self.description = name
        self._succeed = succeed

    def execute(self, params: BaseModel) -> ToolResult:
        del params
        return ToolResult(
            success=self._succeed,
            message=f"{self.name} {'ok' if self._succeed else 'failed'}",
        )


def test_automation_store_roundtrip_and_resolution(tmp_path: Path) -> None:
    store = AutomationStore(tmp_path / "automation.toml")
    gmail = store.upsert_gmail_shortcut(
        name="College Gmail",
        aliases=["college", "campus mail"],
        browser="chrome",
        profile_directory="Profile 1",
        account_index=1,
    )
    folder = store.upsert_folder_bookmark(
        name="Placement Notes",
        aliases=["prep notes"],
        path=str(tmp_path),
    )

    reloaded = AutomationStore(tmp_path / "automation.toml")
    assert reloaded.resolve_gmail_shortcut("campus mail") == gmail
    assert reloaded.folder_bookmark_map()["prep notes"] == str(tmp_path)
    assert reloaded.delete_gmail_shortcut(gmail.id) is True
    assert reloaded.delete_folder_bookmark(folder.id) is True


def test_workflow_store_and_engine_stop_on_error_and_events(tmp_path: Path) -> None:
    wf_store = WorkflowStore(tmp_path / "workflows.toml")
    template = wf_store.create_placement_template(
        profile_directory="Profile 1",
        gmail_account_index=1,
        workspace_folder="Documents",
    )
    assert template.id == "placement-workspace"
    assert wf_store.resolve_workflow("placement") is not None

    registry = ToolRegistry()
    registry.register(_StubTool("open_application", succeed=False))
    registry.register(_StubTool("open_folder", succeed=True))
    bus = EventBus()
    seen_events: list[str] = []
    bus.subscribe_all(lambda name, _data: seen_events.append(name))

    engine = WorkflowEngine(registry, bus, sleep_fn=lambda _s: None)
    wf = WorkflowDefinition(
        id="test-wf",
        name="Test Flow",
        stop_on_error=True,
        steps=[
            WaitStep(seconds=0.1),
            OpenAppStep(app_name="MissingApp"),
            OpenFolderStep(path="Documents"),
        ],
    )
    result = engine.run(wf)
    assert result.success is False
    assert result.passed_steps == 1
    assert result.failed_steps == 1
    assert result.skipped_steps == 1
    assert [s.status for s in result.steps] == ["passed", "failed", "skipped"]
    assert WORKFLOW_STARTED in seen_events
    assert WORKFLOW_STEP_COMPLETED in seen_events
    assert WORKFLOW_COMPLETED in seen_events


@pytest.mark.parametrize(
    ("utterance", "expected_intent", "expected_slots"),
    [
        ("Hey Infinity, run placement workspace", "run_workflow", {"workflow": "placement"}),
        ("start my study workflow please", "run_workflow", {"workflow": "study"}),
        ("open college gmail", "open_gmail", {"shortcut": "college"}),
        ("open gmail account 2", "open_gmail", {"account_index": "2"}),
        ("open gmail", "open_gmail", {}),
        ("open downloads", "open_folder", {"path": "downloads"}),
        ("open folder projects", "open_folder", {"path": "projects"}),
        ("open my resume folder", "open_folder", {"path": "resume"}),
        ("open notepad", "open_app", {"app": "notepad"}),
        ("open file explorer", "open_app", {"app": "file explorer"}),
    ],
)
def test_command_router_phase3_intents(
    utterance: str,
    expected_intent: str,
    expected_slots: dict[str, Any],
) -> None:
    intent = CommandRouter().route(utterance)
    assert intent.name == expected_intent
    assert intent.slots == expected_slots
