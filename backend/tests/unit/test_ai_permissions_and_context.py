"""Unit tests for PermissionManager, ContextBuilder, and GeminiKeyStore."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from infinity.ai.context_builder import ContextBuilder
from infinity.ai.credentials import GeminiKeyStore
from infinity.ai.permissions import PermissionManager
from infinity.ai.schemas import PlannedAction
from infinity.automation.app_store import AppStore
from infinity.automation.automation_store import AutomationStore
from infinity.automation.browser_controller import BrowserProfile
from infinity.automation.workflow_engine import WorkflowStore
from infinity.config.paths import resolve_config_file
from infinity.config.settings import load_settings
from infinity.core.events import EventBus
from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.system_tools import GetTimeTool
from infinity.core.tools.task_tools import CreateTaskTool, DeleteTaskTool
from infinity.database.data_transfer import export_local_data
from infinity.database.engine import DatabaseManager
from infinity.database.task_repository import TaskRepository
from infinity.productivity.task_service import TaskService
from infinity.sync.credentials import MemorySecretStore

pytestmark = pytest.mark.unit


def test_key_store_and_export_scrubbing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    raw_secret_store = MemorySecretStore()
    raw_secret_store.set("gemini_api_key", "AIzaLegacyFirstKey1234")
    key_store = GeminiKeyStore(raw_secret_store)

    # Legacy single key migrates cleanly into the multi-key pool.
    assert key_store.has_api_key() is True
    assert key_store.get_api_key() == "AIzaLegacyFirstKey1234"
    active_id, views = key_store.list_key_views()
    assert active_id == "key-1"
    assert [v.masked_key for v in views] == ["AIza...1234"]

    with pytest.raises(ValueError, match="too short"):
        key_store.set_api_key("short")

    # Adding a second key activates it immediately and preserves the first as backup.
    second = key_store.add_key("AIzaSecondBackup5678", label="Project 2")
    assert second.active is True
    assert second.masked_key == "AIza...5678"
    assert key_store.get_api_key() == "AIzaSecondBackup5678"

    # Sticky failover pins the backup key and puts the failed key in cooldown.
    next_entry = key_store.mark_cooldown_and_pin_next(second.id, cooldown_s=60)
    assert next_entry is not None
    assert next_entry.api_key == "AIzaLegacyFirstKey1234"
    assert key_store.get_api_key() == "AIzaLegacyFirstKey1234"

    # Manual reactivation clears cooldown and switches immediately.
    reactivated = key_store.set_active_key(second.id)
    assert reactivated.in_cooldown is False
    assert key_store.get_api_key() == "AIzaSecondBackup5678"

    cfg_path = resolve_config_file()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text('[ai]\nenabled = true\napi_key = "should-not-export"\n', encoding="utf-8")

    settings = load_settings()
    db = DatabaseManager(settings.resolved_db_file)
    try:
        export = export_local_data(settings, TaskRepository(db))
        assert "api_key" not in export.config.get("ai", {})
    finally:
        db.dispose()

    assert key_store.remove_key(second.id) is True
    assert key_store.get_api_key() == "AIzaLegacyFirstKey1234"

    key_store.delete_api_key()
    assert key_store.has_api_key() is False


def test_permission_manager_modes_validation_and_ttl(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "perm.db")
    try:
        task_service = TaskService(TaskRepository(db), EventBus())
        registry = ToolRegistry()
        registry.register(GetTimeTool())
        registry.register(CreateTaskTool(task_service))
        registry.register(DeleteTaskTool(task_service))

        clock = [datetime(2026, 12, 9, 10, 0, tzinfo=UTC)]
        pm = PermissionManager(
            registry,
            confirmation_mode="destructive",
            confirmation_ttl_s=60,
            now=lambda: clock[0],
        )

        assert pm.evaluate("unknown_tool", {}).allowed is False
        assert pm.evaluate("create_task", {"title": ""}).allowed is False

        safe = pm.evaluate("create_task", {"title": "Study graphs"})
        assert safe.allowed is True
        assert safe.requires_confirmation is False

        destructive = pm.evaluate("delete_task", {"task": "Study graphs"})
        assert destructive.allowed is True
        assert destructive.requires_confirmation is True

        pm.set_confirmation_mode("all")
        all_safe = pm.evaluate("get_time", {})
        assert all_safe.allowed is True
        assert all_safe.requires_confirmation is True

        pending = pm.create_pending(
            original_prompt="remove study task",
            summary="delete_task(task='Study graphs')",
            queued_actions=[
                PlannedAction(step_index=0, tool_name="delete_task", arguments={"task": "Study"})
            ],
            current_step_index=0,
            prior_results=[],
            conversation_turns=[],
        )
        assert len(pm.list_pending()) == 1

        clock[0] = clock[0] + timedelta(seconds=61)
        assert pm.list_pending() == []
        assert pm.pop_pending(pending.id) is None
    finally:
        db.dispose()


def test_context_builder_excludes_secrets_and_includes_catalog(tmp_path: Path) -> None:
    settings = load_settings(
        data_dir=tmp_path / "data",
        apps_file=tmp_path / "apps.toml",
        automation_file=tmp_path / "automation.toml",
        workflows_file=tmp_path / "workflows.toml",
    )
    db = DatabaseManager(settings.resolved_db_file)
    try:
        task_service = TaskService(TaskRepository(db), EventBus())
        task_service.create_task(title="Finish DBMS Lab", priority="high")
        done = task_service.create_task(title="Completed Item")
        task_service.complete_task(done.id)

        builder = ContextBuilder(
            app_store=AppStore(settings.resolved_apps_file),
            automation_store=AutomationStore(settings.resolved_automation_file),
            workflow_store=WorkflowStore(settings.resolved_workflows_file),
            task_service=task_service,
            profile_discoverer=lambda: [
                BrowserProfile(browser="chrome", directory="Default", display_name="Personal")
            ],
            now=lambda: datetime(2026, 12, 9, 14, 30),
        )
        instruction = builder.build_system_instruction()
        assert "2026-12-09 14:30" in instruction
        assert "Finish DBMS Lab" in instruction
        assert "Completed Item" not in instruction
        assert "Personal (chrome:Default)" in instruction
        assert "Notepad" in instruction
    finally:
        db.dispose()
