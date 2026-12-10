"""Unit tests for ActivityRepository SQLite persistence and Alembic 0003 migration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from infinity.database.engine import DatabaseManager
from infinity.monitoring.repository import ActivityRepository

pytestmark = pytest.mark.unit


def test_record_extend_list_delete_and_purge_sessions(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "activity.db")
    repo = ActivityRepository(db)

    t0 = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
    created = repo.record_session(
        kind="app",
        subject="VS Code",
        identifier="code.exe",
        category="productive",
        started_at=t0,
        ended_at=t0 + timedelta(minutes=10),
    )
    assert created.duration_seconds == 600

    extended = repo.extend_session(created.id, ended_at=t0 + timedelta(minutes=15))
    assert extended is not None
    assert extended.duration_seconds == 900

    manual = repo.record_session(
        kind="manual",
        subject="Reading Book",
        identifier="manual",
        category="learning",
        started_at=t0 + timedelta(minutes=20),
        ended_at=t0 + timedelta(minutes=50),
        notes="Chapter 4",
    )
    assert manual.notes == "Chapter 4"

    apps_only = repo.list_sessions(kind="app")
    assert [s.id for s in apps_only] == [created.id]

    assert repo.delete_session(manual.id) is True
    assert repo.delete_session("nonexistent") is False

    pruned = repo.prune_older_than(t0 + timedelta(minutes=5))
    assert pruned == 0

    purged = repo.purge_all()
    assert purged == 1
    assert repo.list_sessions() == []
    db.dispose()


def test_rules_upsert_uniqueness_and_reclassification(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "rules.db")
    repo = ActivityRepository(db)

    t0 = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)
    repo.record_session(
        kind="website",
        subject="youtube.com",
        identifier="youtube.com",
        category="entertainment",
        started_at=t0,
        ended_at=t0 + timedelta(minutes=15),
    )

    first = repo.upsert_rule(kind="domain", pattern="YouTube.com", category="learning")
    second = repo.upsert_rule(kind="domain", pattern="youtube.com", category="productive")
    assert first.id == second.id
    assert second.category == "productive"
    assert len(repo.list_rules()) == 1

    updated_count = repo.reclassify_matching(
        kind="website",
        identifier="youtube.com",
        category="learning",
    )
    assert updated_count == 1
    assert repo.list_sessions()[0].category == "learning"

    assert repo.delete_rule(first.id) is True
    assert repo.list_rules() == []
    db.dispose()
