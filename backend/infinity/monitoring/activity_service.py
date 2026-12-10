"""Core local activity monitoring service: sessions, idle handling, and summaries."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field

from infinity.config.settings import MonitoringSettings
from infinity.core.events import (
    MONITORING_ACTIVITY_UPDATED,
    MONITORING_STATUS_CHANGED,
    EventBus,
)
from infinity.monitoring.classifier import ActivityClassifier, normalize_domain
from infinity.monitoring.repository import (
    ActivityCategory,
    ActivityKind,
    ActivityRepository,
    ActivityRuleRecord,
    ActivitySessionRecord,
    RuleKind,
)

_BROWSER_EXECUTABLES = frozenset(
    {
        "chrome.exe",
        "msedge.exe",
        "brave.exe",
        "firefox.exe",
        "opera.exe",
        "vivaldi.exe",
        "arc.exe",
    }
)
_CHECKPOINT_INTERVAL_S = 60.0
_EXTENSION_CONNECTED_TTL_S = 90.0


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _local_today() -> date:
    return datetime.now().astimezone().date()


def _day_bounds_utc(target_date: date) -> tuple[datetime, datetime]:
    tz = datetime.now().astimezone().tzinfo
    start_local = datetime.combine(target_date, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def _subtract_intervals(
    span: tuple[datetime, datetime],
    covered: list[tuple[datetime, datetime]],
) -> float:
    """Return seconds of `span` not overlapped by any interval in `covered`."""
    start, end = span
    if end <= start:
        return 0.0
    pieces: list[tuple[datetime, datetime]] = [(start, end)]
    for cov_start, cov_end in covered:
        if cov_end <= start or cov_start >= end:
            continue
        next_pieces: list[tuple[datetime, datetime]] = []
        for p_start, p_end in pieces:
            if cov_end <= p_start or cov_start >= p_end:
                next_pieces.append((p_start, p_end))
                continue
            if cov_start > p_start:
                next_pieces.append((p_start, cov_start))
            if cov_end < p_end:
                next_pieces.append((cov_end, p_end))
        pieces = next_pieces
        if not pieces:
            break
    return sum((p_end - p_start).total_seconds() for p_start, p_end in pieces)


@dataclass(frozen=True)
class ForegroundAppEvent:
    """Normalized foreground application change emitted by WindowsMonitor."""

    executable: str
    display_name: str
    window_title: str | None = None
    pid: int = 0
    is_uwp: bool = False
    observed_at: datetime | None = None


class SubjectDuration(BaseModel):
    """Aggregated duration for a single app, domain, or manual label."""

    subject: str
    identifier: str
    category: ActivityCategory
    seconds: int


class DailyActivitySummary(BaseModel):
    """Daily productivity breakdown computed from local SQLite activity sessions."""

    date: str
    total_active_seconds: int = 0
    productive_seconds: int = 0
    learning_seconds: int = 0
    entertainment_seconds: int = 0
    neutral_seconds: int = 0
    break_seconds: int = 0
    unknown_seconds: int = 0
    manual_entries_count: int = 0
    top_apps: list[SubjectDuration] = Field(default_factory=list)
    top_domains: list[SubjectDuration] = Field(default_factory=list)


class MonitoringStatus(BaseModel):
    """Live monitoring state pushed over REST and WebSocket."""

    consent_granted: bool
    enabled: bool
    active: bool
    paused: bool
    paused_until: datetime | None = None
    is_idle: bool = False
    idle_seconds: int = 0
    current_app: str | None = None
    current_app_category: ActivityCategory | None = None
    current_domain: str | None = None
    current_domain_category: ActivityCategory | None = None
    extension_connected: bool = False
    extension_last_seen: datetime | None = None
    native_host_registered: bool = False
    track_window_titles: bool = False
    idle_threshold_s: int = 300


@dataclass
class _OpenSession:
    kind: ActivityKind
    subject: str
    identifier: str
    category: ActivityCategory
    browser: str | None
    window_title: str | None
    started_at: datetime
    last_seen_at: datetime
    last_checkpoint_at: datetime
    db_id: str | None = None


class ActivityService:
    """Coordinates consent, pause controls, active session tracking, and daily analytics."""

    def __init__(
        self,
        settings: MonitoringSettings,
        repository: ActivityRepository,
        classifier: ActivityClassifier,
        events: EventBus,
        *,
        now_fn: Callable[[], datetime] = _utc_now,
        native_host_checker: Callable[[], bool] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._settings = settings
        self._repo = repository
        self._classifier = classifier
        self._events = events
        self._now = now_fn
        self._native_host_checker = native_host_checker or (lambda: False)

        self._paused_until: datetime | None = None
        self._is_idle = False
        self._idle_seconds = 0
        self._active_app: _OpenSession | None = None
        self._active_browser: _OpenSession | None = None
        self._extension_last_seen: datetime | None = None

    def update_settings(self, settings: MonitoringSettings) -> None:
        with self._lock:
            was_active = self._is_monitoring_active_locked(self._now())
            self._settings = settings
            if not settings.consent_granted or not settings.enabled:
                self._flush_all_locked(self._now())
            is_active = self._is_monitoring_active_locked(self._now())
        if was_active != is_active:
            self._publish_status()

    def _is_monitoring_active_locked(self, now: datetime) -> bool:
        if not self._settings.consent_granted or not self._settings.enabled:
            return False
        if self._paused_until is not None:
            if now < self._paused_until:
                return False
            self._paused_until = None
        return True

    def is_monitoring_active(self) -> bool:
        with self._lock:
            return self._is_monitoring_active_locked(self._now())

    def status(self) -> MonitoringStatus:
        now = self._now()
        with self._lock:
            active = self._is_monitoring_active_locked(now)
            ext_connected = (
                self._extension_last_seen is not None
                and (now - self._extension_last_seen).total_seconds() <= _EXTENSION_CONNECTED_TTL_S
            )
            return MonitoringStatus(
                consent_granted=self._settings.consent_granted,
                enabled=self._settings.enabled,
                active=active and not self._is_idle,
                paused=self._settings.consent_granted and not active,
                paused_until=self._paused_until,
                is_idle=self._is_idle,
                idle_seconds=self._idle_seconds,
                current_app=self._active_app.subject if self._active_app else None,
                current_app_category=self._active_app.category if self._active_app else None,
                current_domain=self._active_browser.subject if self._active_browser else None,
                current_domain_category=(
                    self._active_browser.category if self._active_browser else None
                ),
                extension_connected=ext_connected,
                extension_last_seen=self._extension_last_seen,
                native_host_registered=self._native_host_checker(),
                track_window_titles=self._settings.track_window_titles,
                idle_threshold_s=self._settings.idle_threshold_s,
            )

    def _publish_status(self) -> None:
        self._events.publish(MONITORING_STATUS_CHANGED, self.status().model_dump(mode="json"))

    def _publish_activity_updated(self, action: str) -> None:
        self._events.publish(
            MONITORING_ACTIVITY_UPDATED,
            {"action": action, "status": self.status().model_dump(mode="json")},
        )

    def pause(self, *, minutes: int | None = None) -> MonitoringStatus:
        now = self._now()
        with self._lock:
            self._flush_all_locked(now)
            if minutes is not None and minutes > 0:
                self._paused_until = now + timedelta(minutes=minutes)
            else:
                self._paused_until = None
            self._settings = self._settings.model_copy(
                update={"enabled": False if minutes is None else self._settings.enabled}
            )
        self._publish_status()
        return self.status()

    def resume(self) -> MonitoringStatus:
        with self._lock:
            self._paused_until = None
            self._settings = self._settings.model_copy(update={"enabled": True})
        self._publish_status()
        return self.status()

    def _checkpoint_session_locked(self, sess: _OpenSession, end_time: datetime) -> bool:
        if end_time < sess.started_at:
            end_time = sess.started_at
        duration_s = (end_time - sess.started_at).total_seconds()
        if sess.db_id is None:
            if duration_s < self._settings.min_session_s:
                return False
            record = self._repo.record_session(
                kind=sess.kind,
                subject=sess.subject,
                identifier=sess.identifier,
                category=sess.category,
                started_at=sess.started_at,
                ended_at=end_time,
                browser=sess.browser,
                window_title=sess.window_title,
            )
            sess.db_id = record.id
        else:
            self._repo.extend_session(sess.db_id, ended_at=end_time)
        sess.last_checkpoint_at = end_time
        return True

    def _flush_open_locked(
        self,
        attr: Literal["_active_app", "_active_browser"],
        end_time: datetime,
    ) -> bool:
        sess: _OpenSession | None = getattr(self, attr)
        if sess is None:
            return False
        setattr(self, attr, None)
        return self._checkpoint_session_locked(sess, end_time)

    def _flush_all_locked(self, end_time: datetime) -> bool:
        changed_app = self._flush_open_locked("_active_app", end_time)
        changed_browser = self._flush_open_locked("_active_browser", end_time)
        return changed_app or changed_browser

    def flush_active(self) -> None:
        now = self._now()
        with self._lock:
            if self._active_app is not None:
                self._checkpoint_session_locked(self._active_app, now)
            if self._active_browser is not None:
                self._checkpoint_session_locked(self._active_browser, now)

    def on_foreground_changed(self, event: ForegroundAppEvent) -> None:
        now = event.observed_at or self._now()
        exe = event.executable.strip().lower()
        if not exe:
            return
        subject = event.display_name.strip() or exe
        title = (
            event.window_title.strip()[:240]
            if (self._settings.track_window_titles and event.window_title)
            else None
        )

        changed = False
        with self._lock:
            if not self._is_monitoring_active_locked(now) or self._is_idle:
                return

            if (
                self._active_app is not None
                and self._active_app.identifier == exe
                and self._active_app.window_title == title
            ):
                self._active_app.last_seen_at = now
                elapsed = (now - self._active_app.last_checkpoint_at).total_seconds()
                if elapsed >= _CHECKPOINT_INTERVAL_S:
                    changed = self._checkpoint_session_locked(self._active_app, now)
            else:
                changed = self._flush_open_locked("_active_app", now)
                category = self._classifier.classify("app", exe, subject=subject)
                self._active_app = _OpenSession(
                    kind="app",
                    subject=subject,
                    identifier=exe,
                    category=category,
                    browser=None,
                    window_title=title,
                    started_at=now,
                    last_seen_at=now,
                    last_checkpoint_at=now,
                )
                changed = True

        if changed:
            self._publish_activity_updated("foreground_changed")

    def on_idle_changed(
        self,
        *,
        is_idle: bool,
        idle_seconds: int = 0,
        observed_at: datetime | None = None,
    ) -> None:
        now = observed_at or self._now()
        state_changed = False
        with self._lock:
            self._idle_seconds = max(0, idle_seconds)
            if is_idle and not self._is_idle:
                idle_start = now - timedelta(seconds=self._idle_seconds)
                if self._active_app is not None:
                    end_at = max(idle_start, self._active_app.started_at)
                    self._flush_open_locked("_active_app", end_at)
                if self._active_browser is not None:
                    end_at = max(idle_start, self._active_browser.started_at)
                    self._flush_open_locked("_active_browser", end_at)
                self._is_idle = True
                state_changed = True
            elif not is_idle and self._is_idle:
                self._is_idle = False
                self._idle_seconds = 0
                state_changed = True
        if state_changed:
            self._publish_status()

    def on_sleep_gap(self, last_seen_at: datetime, resumed_at: datetime) -> None:
        """Close open sessions at the last seen pre-sleep timestamp."""
        del resumed_at
        with self._lock:
            flushed = self._flush_all_locked(last_seen_at)
        if flushed:
            self._publish_activity_updated("sleep_gap_closed")

    def tick(self) -> None:
        """Periodic check to auto-resume timed pauses and checkpoint long open sessions."""
        now = self._now()
        resumed = False
        checkpointed = False
        with self._lock:
            had_timer = self._paused_until is not None
            active = self._is_monitoring_active_locked(now)
            if had_timer and self._paused_until is None and active:
                resumed = True
            if active and not self._is_idle:
                if (
                    self._active_app is not None
                    and (now - self._active_app.last_checkpoint_at).total_seconds()
                    >= _CHECKPOINT_INTERVAL_S
                ):
                    self._active_app.last_seen_at = now
                    checkpointed = (
                        self._checkpoint_session_locked(self._active_app, now) or checkpointed
                    )
                if (
                    self._active_browser is not None
                    and (now - self._active_browser.last_checkpoint_at).total_seconds()
                    >= _CHECKPOINT_INTERVAL_S
                ):
                    self._active_browser.last_seen_at = now
                    checkpointed = (
                        self._checkpoint_session_locked(self._active_browser, now) or checkpointed
                    )
        if resumed:
            self._publish_status()
        elif checkpointed:
            self._publish_activity_updated("checkpoint")

    def on_browser_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Ingest a domain event from the browser extension via Named Pipe."""
        now = self._now()
        event_type = str(payload.get("type") or "domain_heartbeat").strip().lower()
        browser = str(payload.get("browser") or "chrome").strip().lower()[:24] or "chrome"
        raw_domain = str(payload.get("domain") or "")

        with self._lock:
            self._extension_last_seen = now
            active = (
                self._is_monitoring_active_locked(now)
                and self._settings.browser_extension_enabled
                and not self._is_idle
            )
            if not active:
                self._flush_open_locked("_active_browser", now)
                return {
                    "ok": True,
                    "consent_granted": self._settings.consent_granted,
                    "monitoring_active": False,
                }

            if event_type == "domain_inactive":
                flushed = self._flush_open_locked("_active_browser", now)
            else:
                domain = normalize_domain(raw_domain)
                if not domain:
                    return {
                        "ok": False,
                        "error": "Invalid or internal domain ignored.",
                        "consent_granted": self._settings.consent_granted,
                        "monitoring_active": True,
                    }
                if self._active_browser is not None and self._active_browser.identifier == domain:
                    self._active_browser.last_seen_at = now
                    if (
                        now - self._active_browser.last_checkpoint_at
                    ).total_seconds() >= _CHECKPOINT_INTERVAL_S:
                        self._checkpoint_session_locked(self._active_browser, now)
                    flushed = False
                else:
                    self._flush_open_locked("_active_browser", now)
                    category = self._classifier.classify("website", domain, subject=domain)
                    self._active_browser = _OpenSession(
                        kind="website",
                        subject=domain,
                        identifier=domain,
                        category=category,
                        browser=browser,
                        window_title=None,
                        started_at=now,
                        last_seen_at=now,
                        last_checkpoint_at=now,
                    )
                    flushed = True

        if flushed:
            self._publish_activity_updated("browser_updated")
        return {
            "ok": True,
            "consent_granted": True,
            "monitoring_active": True,
        }

    def log_manual_activity(
        self,
        *,
        title: str,
        category: ActivityCategory,
        duration_minutes: int,
        started_at: datetime | None = None,
        notes: str = "",
    ) -> ActivitySessionRecord:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Activity title must not be empty.")
        if duration_minutes < 1 or duration_minutes > 1440:
            raise ValueError("Duration must be between 1 and 1440 minutes.")

        end_at = started_at + timedelta(minutes=duration_minutes) if started_at else self._now()
        start_at = end_at - timedelta(minutes=duration_minutes)
        record = self._repo.record_session(
            kind="manual",
            subject=clean_title,
            identifier="manual",
            category=category,
            started_at=start_at,
            ended_at=end_at,
            notes=notes,
        )
        self._publish_activity_updated("manual_logged")
        return record

    def list_sessions(
        self,
        *,
        target_date: date | None = None,
        kind: ActivityKind | None = None,
        category: ActivityCategory | None = None,
        limit: int = 500,
    ) -> list[ActivitySessionRecord]:
        self.flush_active()
        start_at: datetime | None = None
        end_at: datetime | None = None
        if target_date is not None:
            start_at, end_at = _day_bounds_utc(target_date)
        return self._repo.list_sessions(
            start_at=start_at,
            end_at=end_at,
            kind=kind,
            category=category,
            limit=limit,
        )

    def delete_session(self, session_id: str) -> bool:
        deleted = self._repo.delete_session(session_id)
        if deleted:
            self._publish_activity_updated("session_deleted")
        return deleted

    def list_rules(self) -> list[ActivityRuleRecord]:
        return self._repo.list_rules()

    def upsert_rule(
        self,
        *,
        kind: RuleKind,
        pattern: str,
        category: ActivityCategory,
        reclassify_existing: bool = True,
    ) -> ActivityRuleRecord:
        clean_pattern = normalize_domain(pattern) if kind == "domain" else pattern.strip().lower()
        if not clean_pattern:
            raise ValueError("Rule pattern must not be empty.")
        rule = self._repo.upsert_rule(kind=kind, pattern=clean_pattern, category=category)
        self._classifier.reload_rules()
        if reclassify_existing:
            target_kind: ActivityKind = "website" if kind == "domain" else "app"
            self._repo.reclassify_matching(
                kind=target_kind,
                identifier=clean_pattern,
                category=category,
            )
            with self._lock:
                if (
                    target_kind == "app"
                    and self._active_app is not None
                    and self._active_app.identifier == clean_pattern
                ):
                    self._active_app.category = category
                if (
                    target_kind == "website"
                    and self._active_browser is not None
                    and self._active_browser.identifier == clean_pattern
                ):
                    self._active_browser.category = category
        self._publish_activity_updated("rule_updated")
        return rule

    def delete_rule(self, rule_id: str) -> bool:
        deleted = self._repo.delete_rule(rule_id)
        if deleted:
            self._classifier.reload_rules()
            self._publish_activity_updated("rule_deleted")
        return deleted

    def daily_summary(self, target_date: date | None = None) -> DailyActivitySummary:
        self.flush_active()
        day = target_date or _local_today()
        day_start, day_end = _day_bounds_utc(day)
        sessions = self._repo.list_sessions(start_at=day_start, end_at=day_end, limit=5000)

        clipped: list[tuple[ActivitySessionRecord, datetime, datetime]] = []
        website_intervals: list[tuple[datetime, datetime]] = []
        for sess in sessions:
            s = max(sess.started_at, day_start)
            e = min(sess.ended_at, day_end)
            if e <= s:
                continue
            clipped.append((sess, s, e))
            if sess.kind == "website":
                website_intervals.append((s, e))

        cat_seconds: dict[ActivityCategory, float] = {
            "productive": 0.0,
            "learning": 0.0,
            "entertainment": 0.0,
            "neutral": 0.0,
            "break": 0.0,
            "unknown": 0.0,
        }
        app_totals: dict[str, tuple[str, ActivityCategory, float]] = {}
        domain_totals: dict[str, tuple[ActivityCategory, float]] = {}
        manual_count = 0

        for sess, s, e in clipped:
            raw_sec = (e - s).total_seconds()
            if sess.kind == "manual":
                manual_count += 1
                cat_seconds[sess.category] += raw_sec
            elif sess.kind == "website":
                cat_seconds[sess.category] += raw_sec
                prev_cat, prev_sec = domain_totals.get(sess.identifier, (sess.category, 0.0))
                domain_totals[sess.identifier] = (prev_cat, prev_sec + raw_sec)
            elif sess.kind == "app":
                prev_subj, prev_cat, prev_sec = app_totals.get(
                    sess.identifier, (sess.subject, sess.category, 0.0)
                )
                app_totals[sess.identifier] = (prev_subj, prev_cat, prev_sec + raw_sec)

                effective_sec = (
                    _subtract_intervals((s, e), website_intervals)
                    if sess.identifier in _BROWSER_EXECUTABLES
                    else raw_sec
                )
                cat_seconds[sess.category] += effective_sec

        rounded_cats = {k: round(v) for k, v in cat_seconds.items()}
        total_active = sum(rounded_cats.values())

        top_apps = sorted(
            (
                SubjectDuration(
                    subject=subj,
                    identifier=ident,
                    category=cat,
                    seconds=round(sec),
                )
                for ident, (subj, cat, sec) in app_totals.items()
                if round(sec) > 0
            ),
            key=lambda item: item.seconds,
            reverse=True,
        )[:10]

        top_domains = sorted(
            (
                SubjectDuration(
                    subject=ident,
                    identifier=ident,
                    category=cat,
                    seconds=round(sec),
                )
                for ident, (cat, sec) in domain_totals.items()
                if round(sec) > 0
            ),
            key=lambda item: item.seconds,
            reverse=True,
        )[:10]

        return DailyActivitySummary(
            date=day.isoformat(),
            total_active_seconds=total_active,
            productive_seconds=rounded_cats["productive"],
            learning_seconds=rounded_cats["learning"],
            entertainment_seconds=rounded_cats["entertainment"],
            neutral_seconds=rounded_cats["neutral"],
            break_seconds=rounded_cats["break"],
            unknown_seconds=rounded_cats["unknown"],
            manual_entries_count=manual_count,
            top_apps=top_apps,
            top_domains=top_domains,
        )

    def prune_expired(self) -> int:
        cutoff = self._now() - timedelta(days=self._settings.retention_days)
        return self._repo.prune_older_than(cutoff)

    def purge_all(self) -> int:
        with self._lock:
            self._active_app = None
            self._active_browser = None
        deleted = self._repo.purge_all()
        self._publish_activity_updated("purged")
        return deleted

    def shutdown(self) -> None:
        now = self._now()
        with self._lock:
            self._flush_all_locked(now)
