"""Unit tests for SQLite/Alembic persistence, TaskService, task tools, and data transfer."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from infinity.config.settings import load_settings
from infinity.core.bootstrap import build_core_components
from infinity.core.events import TASKS_UPDATED, EventBus
from infinity.database.data_transfer import export_local_data, purge_local_tasks
from infinity.database.engine import DatabaseManager
from infinity.database.migrations import run_migrations
from infinity.database.task_repository import TaskRepository
from infinity.productivity.task_service import TaskService
from infinity.sync.credentials import MemorySecretStore

pytestmark = pytest.mark.unit


def test_alembic_migrations_and_sqlite_pragmas(tmp_path: Path) -> None:
    db_path = tmp_path / "infinity.db"
    run_migrations(db_path)
    run_migrations(db_path)

    with sqlite3.connect(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    assert {"alembic_version", "tasks", "sync_outbox", "sync_state"}.issubset(tables)

    db = DatabaseManager(db_path)
    try:
        TaskRepository(db).list_tasks()
        with sqlite3.connect(db_path) as conn:
            journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(journal_mode).lower() == "wal"
    finally:
        db.dispose()


def test_task_service_crud_summary_and_events(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "tasks.db")
    repo = TaskRepository(db)
    events = EventBus()
    published: list[tuple[str, dict[str, object]]] = []
    events.subscribe(TASKS_UPDATED, lambda name, payload: published.append((name, payload)))

    service = TaskService(repo, events)
    try:
        past_due = datetime.now(UTC) - timedelta(hours=4)
        first = service.create_task(
            title="Finish report",
            description="Q4 summary",
            priority="high",
            category="work",
            due_at=past_due,
            estimated_minutes=45,
        )
        second = service.create_task(
            title="Review pull request",
            priority="urgent",
            category="coding",
        )
        assert len(service.list_tasks()) == 2
        assert len(service.list_tasks(priority="urgent")) == 1
        assert len(service.list_tasks(search="report")) == 1
        assert service.summary().by_priority["urgent"] == 1

        completed = service.complete_task(second.id)
        assert completed is not None
        assert completed.status == "done"
        assert completed.completed_at is not None

        summary = service.summary()
        assert summary.total == 2
        assert summary.completed == 1
        assert summary.pending == 1
        assert summary.overdue == 1
        assert summary.completion_pct == 50.0
        assert summary.by_priority["high"] == 1
        assert summary.by_priority["urgent"] == 0

        reopened = service.reopen_task("Review pull request")
        assert reopened is not None
        assert reopened.status == "todo"
        assert reopened.completed_at is None

        deleted = service.delete_task(first.id)
        assert deleted is not None
        deleted_row = repo.get_by_id(first.id, include_deleted=True)
        assert deleted_row is not None
        assert deleted_row.deleted_at is not None
        assert len(service.list_tasks()) == 1
        assert len(repo.list_tasks(include_deleted=True)) == 2
        assert published[-1][0] == TASKS_UPDATED
    finally:
        db.dispose()


def test_task_voice_commands_and_data_transfer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    settings = load_settings()

    # Simulate stray credentials accidentally placed into config.toml; export must strip them.
    from infinity.config.paths import resolve_config_file

    cfg_path = resolve_config_file()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        '[sync]\nenabled = false\nsupabase_url = "https://example.supabase.co"\n'
        'service_role_key = "must-not-export"\naccess_token = "must-not-export"\n',
        encoding="utf-8",
    )

    components = build_core_components(settings, secret_store=MemorySecretStore())
    try:
        add_reply = components.assistant.handle_text("add task prepare phase 4 demo")
        assert add_reply.success
        assert "Added task" in add_reply.message

        list_reply = components.assistant.handle_text("what are my pending tasks")
        assert list_reply.success
        assert "prepare phase 4 demo" in list_reply.message

        done_reply = components.assistant.handle_text("complete task prepare phase 4 demo")
        assert done_reply.success
        assert "done" in done_reply.message.lower()

        export = export_local_data(settings, components.task_repo)
        assert len(export.tasks) == 1
        sync_cfg = export.config.get("sync", {})
        assert "service_role_key" not in sync_cfg
        assert "access_token" not in sync_cfg

        del_reply = components.assistant.handle_text("delete task prepare phase 4 demo")
        assert del_reply.success
        assert "removed task" in del_reply.message.lower()
        assert components.task_service.list_tasks() == []

        purged = purge_local_tasks(components.task_repo)
        assert purged == 1
        assert components.task_repo.list_tasks(include_deleted=True) == []
    finally:
        components.db.dispose()
