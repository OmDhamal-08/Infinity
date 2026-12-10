"""Unit tests for AgentOrchestrator planning, execution, confirmation, and hybrid routing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from infinity.ai.gemini_client import AIProviderError, ProviderFunctionCall, ProviderTurn
from infinity.ai.schemas import AIModelInfo
from infinity.automation.app_controller import AppController, LaunchResult
from infinity.automation.app_registry import AppEntry
from infinity.config.settings import AISettings, load_settings
from infinity.core.bootstrap import build_core_components
from infinity.core.events import (
    AI_CONFIRMATION_REQUIRED,
    AI_CONFIRMATION_RESOLVED,
    AI_PLAN_COMPLETED,
)
from infinity.core.tool_registry import Tool
from infinity.sync.credentials import MemorySecretStore

pytestmark = pytest.mark.unit


class _StubAppController(AppController):
    def __init__(self) -> None:
        super().__init__()
        self.launched: list[str] = []

    def launch(self, entry: AppEntry) -> LaunchResult:
        self.launched.append(entry.name)
        return LaunchResult(success=True, message=f"Opened {entry.name}.", pid=101)


class _ScriptedGeminiProvider:
    def __init__(self, turns: list[ProviderTurn | Exception]) -> None:
        self._turns = list(turns)
        self.calls: list[list[Any]] = []

    def generate_turn(
        self,
        *,
        api_key: str,
        model: str,
        system_instruction: str,
        turns: list[Any],
        tools: list[Tool],
        temperature: float,
        timeout_s: float,
    ) -> ProviderTurn:
        del api_key, model, system_instruction, tools, temperature, timeout_s
        self.calls.append(list(turns))
        if not self._turns:
            return ProviderTurn(text="Done.")
        next_item = self._turns.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return next_item

    def health_ping(self, *, api_key: str, model: str, timeout_s: float) -> str:
        del api_key, model, timeout_s
        return "OK"

    def list_models(self, *, api_key: str, timeout_s: float) -> list[AIModelInfo]:
        del api_key, timeout_s
        return [AIModelInfo(id="gemini-3.6-flash", display_name="Gemini 3.6 Flash")]


def _build_env(tmp_path: Path, provider: _ScriptedGeminiProvider, *, enabled: bool = True):
    settings = load_settings(
        data_dir=tmp_path / "data",
        apps_file=tmp_path / "apps.toml",
        automation_file=tmp_path / "automation.toml",
        workflows_file=tmp_path / "workflows.toml",
        ai=AISettings(enabled=enabled, privacy_notice_acknowledged=True),
    )
    app_ctrl = _StubAppController()
    ai_secrets = MemorySecretStore()
    ai_secrets.set("gemini_api_key", "AIzaFakeTestKey123456")
    components = build_core_components(
        settings,
        app_controller=app_ctrl,
        secret_store=MemorySecretStore(),
        ai_secret_store=ai_secrets,
        gemini_provider=provider,
    )
    return components, app_ctrl


def test_local_first_routing_never_calls_gemini_for_offline_commands(tmp_path: Path) -> None:
    provider = _ScriptedGeminiProvider([ProviderTurn(text="Should not run")])
    components, app_ctrl = _build_env(tmp_path, provider, enabled=True)
    try:
        res = components.assistant.handle_text("open notepad")
        assert res.success is True
        assert app_ctrl.launched == ["Notepad"]
        assert provider.calls == []
    finally:
        components.db.dispose()


def test_multi_step_natural_language_plan_executes_safely(tmp_path: Path) -> None:
    provider = _ScriptedGeminiProvider(
        [
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(
                        name="create_task",
                        args={"title": "Revise OS scheduling", "priority": "high"},
                    ),
                    ProviderFunctionCall(
                        name="open_application",
                        args={"app_name": "Notepad"},
                    ),
                ],
                raw_model_content={"role": "model", "parts": ["calls"]},
            ),
            ProviderTurn(text="Added 'Revise OS scheduling' and opened Notepad."),
        ]
    )
    components, app_ctrl = _build_env(tmp_path, provider)
    completed_events: list[dict[str, Any]] = []
    components.events.subscribe(AI_PLAN_COMPLETED, lambda _, p: completed_events.append(p))

    try:
        res = components.assistant.handle_text(
            "add a high priority task to revise OS scheduling and open Notepad"
        )
        assert res.success is True
        assert res.intent == "ai_agent"
        assert "Revise OS scheduling" in res.message
        assert app_ctrl.launched == ["Notepad"]
        tasks = components.task_service.list_tasks()
        assert len(tasks) == 1
        assert tasks[0].priority == "high"
        assert len(completed_events) == 1
        assert len(completed_events[0]["steps"]) == 2
    finally:
        components.db.dispose()


def test_destructive_action_pauses_for_confirmation_and_resolves_via_text(
    tmp_path: Path,
) -> None:
    provider = _ScriptedGeminiProvider(
        [
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(name="delete_task", args={"task": "Old draft"}),
                    ProviderFunctionCall(name="open_application", args={"app_name": "Notepad"}),
                ],
                raw_model_content={"role": "model", "parts": ["calls"]},
            ),
            ProviderTurn(text="Removed 'Old draft' and opened Notepad."),
        ]
    )
    components, app_ctrl = _build_env(tmp_path, provider)
    req_events: list[dict[str, Any]] = []
    res_events: list[dict[str, Any]] = []
    components.events.subscribe(AI_CONFIRMATION_REQUIRED, lambda _, p: req_events.append(p))
    components.events.subscribe(AI_CONFIRMATION_RESOLVED, lambda _, p: res_events.append(p))

    try:
        components.task_service.create_task(title="Old draft")

        paused = components.assistant.handle_text("clean up my old draft task and open Notepad")
        assert paused.success is True
        assert paused.intent == "ai_confirmation"
        assert len(req_events) == 1
        assert len(components.task_service.list_tasks()) == 1
        assert app_ctrl.launched == []

        confirmed = components.assistant.handle_text("confirm")
        assert confirmed.success is True
        assert confirmed.intent == "ai_agent"
        assert components.task_service.list_tasks() == []
        assert app_ctrl.launched == ["Notepad"]
        assert len(res_events) == 1
        assert res_events[0]["approved"] is True
    finally:
        components.db.dispose()


def test_rejection_and_provider_error_fallback(tmp_path: Path) -> None:
    provider = _ScriptedGeminiProvider(
        [
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(name="delete_task", args={"task": "Keep me"}),
                ],
            ),
            AIProviderError("Gemini rate limit reached."),
        ]
    )
    components, _ = _build_env(tmp_path, provider)
    try:
        components.task_service.create_task(title="Keep me")

        paused = components.assistant.handle_text("remove keep me please")
        assert paused.intent == "ai_confirmation"

        rejected = components.assistant.handle_text("cancel")
        assert rejected.success is False
        assert "Cancelled" in rejected.message
        assert len(components.task_service.list_tasks()) == 1

        err_res = components.assistant.handle_text("summarize my week")
        assert err_res.success is False
        assert err_res.intent == "ai_error"
        assert "rate limit" in err_res.message.lower()
    finally:
        components.db.dispose()


def test_sticky_429_failover_switches_once_and_pins_backup(tmp_path: Path) -> None:
    seen_keys: list[str] = []

    class _KeyAwareProvider:
        def generate_turn(
            self,
            *,
            api_key: str,
            model: str,
            system_instruction: str,
            turns: list[Any],
            tools: list[Tool],
            temperature: float,
            timeout_s: float,
        ) -> ProviderTurn:
            del model, system_instruction, turns, tools, temperature, timeout_s
            seen_keys.append(api_key)
            if api_key == "AIzaExhaustedFirst1":
                raise AIProviderError(
                    "Gemini rate limit or quota reached.",
                    status_code=429,
                    retryable_with_next_key=True,
                )
            return ProviderTurn(text=f"Answered using {api_key[-4:]}")

        def health_ping(self, *, api_key: str, model: str, timeout_s: float) -> str:
            del api_key, model, timeout_s
            return "OK"

        def list_models(self, *, api_key: str, timeout_s: float) -> list[AIModelInfo]:
            del api_key, timeout_s
            return []

    settings = load_settings(
        data_dir=tmp_path / "data",
        apps_file=tmp_path / "apps.toml",
        automation_file=tmp_path / "automation.toml",
        workflows_file=tmp_path / "workflows.toml",
        ai=AISettings(enabled=True, privacy_notice_acknowledged=True),
    )
    ai_secrets = MemorySecretStore()
    components = build_core_components(
        settings,
        secret_store=MemorySecretStore(),
        ai_secret_store=ai_secrets,
        gemini_provider=_KeyAwareProvider(),
    )
    try:
        components.ai_key_store.add_key("AIzaHealthyBackup2", label="Backup")
        first = components.ai_key_store.add_key("AIzaExhaustedFirst1", label="Primary")
        assert first.active is True

        # Request 1 hits 429 on First1, fails over once to Backup2, and pins Backup2.
        r1 = components.assistant.handle_text("plan my study evening")
        assert r1.success is True
        assert "kup2" in r1.message
        assert seen_keys == ["AIzaExhaustedFirst1", "AIzaHealthyBackup2"]

        # Request 2 goes straight to Backup2 on first try (0 ms failover overhead).
        seen_keys.clear()
        r2 = components.assistant.handle_text("summarize my focus goals")
        assert r2.success is True
        assert seen_keys == ["AIzaHealthyBackup2"]
    finally:
        components.db.dispose()


def test_text_confirm_resolves_even_when_multiple_pending_exist(tmp_path: Path) -> None:
    provider = _ScriptedGeminiProvider(
        [
            ProviderTurn(
                function_calls=[ProviderFunctionCall(name="delete_task", args={"task": "Task A"})]
            ),
            ProviderTurn(
                function_calls=[ProviderFunctionCall(name="delete_task", args={"task": "Task B"})]
            ),
        ]
    )
    components, _ = _build_env(tmp_path, provider)
    try:
        components.task_service.create_task(title="Task A")
        components.task_service.create_task(title="Task B")

        p1 = components.assistant.handle_text("please clean up task a")
        p2 = components.assistant.handle_text("please clean up task b")
        assert p1.intent == "ai_confirmation"
        assert p2.intent == "ai_confirmation"
        assert len(components.ai_permissions.list_pending()) == 2

        assert components.assistant.is_pending_confirmation_reply("Confirm.") is True
        assert components.assistant.is_pending_confirmation_reply("random chatter") is False

        # Bare "Confirm." approves the latest pending confirmation (Task B), then Task A.
        r1 = components.assistant.handle_text("Confirm.")
        assert r1.success is True
        remaining_titles = [t.title for t in components.task_service.list_tasks()]
        assert remaining_titles == ["Task A"]

        r2 = components.assistant.handle_text("yes confirm")
        assert r2.success is True
        assert components.task_service.list_tasks() == []
    finally:
        components.db.dispose()


def test_compound_and_rich_task_commands_delegate_to_gemini_while_simple_stay_offline(
    tmp_path: Path,
) -> None:
    provider = _ScriptedGeminiProvider(
        [
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(
                        name="create_task",
                        args={
                            "title": "Revise OS",
                            "priority": "high",
                            "estimated_minutes": 90,
                        },
                    ),
                    ProviderFunctionCall(name="open_application", args={"app_name": "Notepad"}),
                ]
            ),
            ProviderTurn(
                function_calls=[
                    ProviderFunctionCall(name="complete_task", args={"task": "Revise OS"}),
                    ProviderFunctionCall(name="open_application", args={"app_name": "Notepad"}),
                ]
            ),
        ]
    )
    components, app_ctrl = _build_env(tmp_path, provider)
    try:
        # Simple task with "and" between nouns stays offline (0 Gemini calls).
        simple = components.assistant.handle_text("add task buy milk and eggs")
        assert simple.success is True
        assert simple.intent == "create_task"
        assert provider.calls == []

        # Compound task + app launch delegates to Gemini instead of creating one garbled task.
        compound = components.assistant.handle_text(
            "add a high priority task to revise OS for 90 minutes and open Notepad"
        )
        assert compound.success is True
        assert compound.intent == "ai_agent"
        assert len(provider.calls) == 1
        assert app_ctrl.launched == ["Notepad"]
        os_task = components.task_service.resolve_task("Revise OS")
        assert os_task is not None
        assert os_task.priority == "high"
        assert os_task.estimated_minutes == 90

        # Compound complete + open also delegates to Gemini cleanly.
        comp2 = components.assistant.handle_text("complete task Revise OS and open Notepad")
        assert comp2.success is True
        assert comp2.intent == "ai_agent"
        assert len(provider.calls) == 2
        done_task = components.task_service.resolve_task("Revise OS")
        assert done_task is not None
        assert done_task.status == "done"
    finally:
        components.db.dispose()
