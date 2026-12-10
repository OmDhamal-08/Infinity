"""Unit tests for ActivityService consent, idle cutoffs, browser deduplication, and pauses."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from infinity.automation.app_store import AppStore
from infinity.config.settings import MonitoringSettings
from infinity.core.events import EventBus
from infinity.database.engine import DatabaseManager
from infinity.monitoring.activity_service import ActivityService, ForegroundAppEvent
from infinity.monitoring.classifier import ActivityClassifier
from infinity.monitoring.repository import ActivityRepository

pytestmark = pytest.mark.unit


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs: int) -> datetime:
        self.current += timedelta(**kwargs)
        return self.current


def _build_service(
    tmp_path: Path,
    *,
    consent_granted: bool = True,
    min_session_s: int = 2,
    start: datetime | None = None,
) -> tuple[ActivityService, FakeClock, DatabaseManager]:
    clock = FakeClock(start or datetime(2026, 12, 10, 9, 0, tzinfo=UTC))
    db = DatabaseManager(tmp_path / "service.db")
    repo = ActivityRepository(db)
    app_store = AppStore(tmp_path / "apps.toml")
    classifier = ActivityClassifier(app_store, repo)
    settings = MonitoringSettings(consent_granted=consent_granted, min_session_s=min_session_s)
    service = ActivityService(settings, repo, classifier, EventBus(), now_fn=clock)
    return service, clock, db


def test_consent_gate_ignores_foreground_and_browser_events(tmp_path: Path) -> None:
    service, clock, db = _build_service(tmp_path, consent_granted=False)
    service.on_foreground_changed(ForegroundAppEvent(executable="code.exe", display_name="VS Code"))
    clock.advance(minutes=10)
    reply = service.on_browser_event({"type": "domain_heartbeat", "domain": "github.com"})
    assert reply["monitoring_active"] is False
    assert service.list_sessions() == []
    db.dispose()


def test_flicker_filtering_and_idle_cutoff_exclude_afk_time(tmp_path: Path) -> None:
    service, clock, db = _build_service(tmp_path, min_session_s=3)
    service.on_foreground_changed(ForegroundAppEvent(executable="code.exe", display_name="VS Code"))
    clock.advance(seconds=1)
    # 1-second flicker in VS Code is discarded; 1-second flicker in Explorer is discarded too.
    service.on_foreground_changed(
        ForegroundAppEvent(executable="explorer.exe", display_name="File Explorer")
    )
    clock.advance(seconds=1)
    service.on_foreground_changed(
        ForegroundAppEvent(executable="notepad.exe", display_name="Notepad")
    )
    clock.advance(minutes=10)
    # Idle detected after 5 minutes (300s) -> Notepad session ends at +5m, not +10m.
    service.on_idle_changed(is_idle=True, idle_seconds=300, observed_at=clock.current)

    sessions = service.list_sessions()
    assert len(sessions) == 1
    assert sessions[0].identifier == "notepad.exe"
    assert sessions[0].duration_seconds == 300
    db.dispose()


def test_browser_domain_deduplicates_chrome_app_overlap_in_summary(tmp_path: Path) -> None:
    # Choose noon UTC to stay safely within one local calendar day across timezones.
    base = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    service, clock, db = _build_service(tmp_path, start=base)
    service.upsert_rule(kind="app", pattern="chrome.exe", category="neutral")

    service.on_foreground_changed(
        ForegroundAppEvent(executable="chrome.exe", display_name="Chrome")
    )
    reply = service.on_browser_event({"type": "domain_heartbeat", "domain": "youtube.com"})
    assert reply["monitoring_active"] is True
    clock.advance(minutes=10)
    service.on_browser_event({"type": "domain_inactive"})
    clock.advance(minutes=5)
    # User leaves Chrome for VS Code after 15m in Chrome (10m youtube.com + 5m neutral Chrome).
    service.on_foreground_changed(ForegroundAppEvent(executable="code.exe", display_name="VS Code"))
    clock.advance(minutes=10)
    service.pause()

    target_day = base.astimezone().date()
    summary = service.daily_summary(target_day)
    assert summary.entertainment_seconds == 600  # 10m youtube.com
    assert summary.neutral_seconds == 300  # 5m uncovered Chrome time
    assert summary.productive_seconds == 600  # 10m VS Code
    assert summary.total_active_seconds == 1500  # 25m total, no double-count
    assert summary.top_domains[0].identifier == "youtube.com"
    db.dispose()


def test_timed_pause_auto_resumes_and_manual_activity_logs(tmp_path: Path) -> None:
    base = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    service, clock, db = _build_service(tmp_path, start=base)

    paused = service.pause(minutes=15)
    assert paused.paused is True
    clock.advance(minutes=16)
    service.tick()
    assert service.status().paused is False

    manual = service.log_manual_activity(
        title="Algorithms Textbook",
        category="learning",
        duration_minutes=40,
        notes="Dynamic programming",
    )
    assert manual.duration_seconds == 2400
    summary = service.daily_summary(base.astimezone().date())
    assert summary.learning_seconds == 2400
    assert summary.manual_entries_count == 1
    db.dispose()
