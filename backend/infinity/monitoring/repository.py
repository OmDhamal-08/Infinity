"""SQLAlchemy repository for local activity sessions and classification rules."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import delete, select

from infinity.database.engine import DatabaseManager
from infinity.database.models import ActivityRuleModel, ActivitySessionModel, utc_now

ActivityKind = Literal["app", "website", "manual"]
ActivityCategory = Literal[
    "productive",
    "learning",
    "entertainment",
    "neutral",
    "break",
    "unknown",
]
RuleKind = Literal["app", "domain"]


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class ActivitySessionRecord(BaseModel):
    """Typed view of a persisted local activity session."""

    id: str
    kind: ActivityKind
    subject: str
    identifier: str
    category: ActivityCategory
    browser: str | None = None
    window_title: str | None = None
    notes: str = ""
    started_at: datetime
    ended_at: datetime
    duration_seconds: int
    created_at: datetime


class ActivityRuleRecord(BaseModel):
    """User-defined category override for an application executable or domain."""

    id: str
    kind: RuleKind
    pattern: str
    category: ActivityCategory
    updated_at: datetime


def _to_session_record(model: ActivitySessionModel) -> ActivitySessionRecord:
    return ActivitySessionRecord(
        id=model.id,
        kind=model.kind,  # type: ignore[arg-type]
        subject=model.subject,
        identifier=model.identifier,
        category=model.category,  # type: ignore[arg-type]
        browser=model.browser,
        window_title=model.window_title,
        notes=model.notes,
        started_at=_as_utc(model.started_at),
        ended_at=_as_utc(model.ended_at),
        duration_seconds=model.duration_seconds,
        created_at=_as_utc(model.created_at),
    )


def _to_rule_record(model: ActivityRuleModel) -> ActivityRuleRecord:
    return ActivityRuleRecord(
        id=model.id,
        kind=model.kind,  # type: ignore[arg-type]
        pattern=model.pattern,
        category=model.category,  # type: ignore[arg-type]
        updated_at=_as_utc(model.updated_at),
    )


class ActivityRepository:
    """Persists local activity sessions and user classification rules in SQLite."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def record_session(
        self,
        *,
        kind: ActivityKind,
        subject: str,
        identifier: str,
        category: ActivityCategory,
        started_at: datetime,
        ended_at: datetime,
        browser: str | None = None,
        window_title: str | None = None,
        notes: str = "",
    ) -> ActivitySessionRecord:
        start_utc = _as_utc(started_at)
        end_utc = _as_utc(ended_at)
        if end_utc < start_utc:
            end_utc = start_utc
        duration = max(0, round((end_utc - start_utc).total_seconds()))

        with self._db.session() as sess:
            model = ActivitySessionModel(
                id=str(uuid.uuid4()),
                kind=kind,
                subject=subject.strip()[:240] or identifier[:240],
                identifier=identifier.strip().lower()[:240],
                category=category,
                browser=browser.strip().lower()[:24] if browser else None,
                window_title=window_title.strip()[:240] if window_title else None,
                notes=notes.strip()[:1000],
                started_at=start_utc,
                ended_at=end_utc,
                duration_seconds=duration,
                created_at=utc_now(),
            )
            sess.add(model)
            sess.flush()
            return _to_session_record(model)

    def extend_session(
        self,
        session_id: str,
        *,
        ended_at: datetime,
    ) -> ActivitySessionRecord | None:
        end_utc = _as_utc(ended_at)
        with self._db.session() as sess:
            model = sess.get(ActivitySessionModel, session_id)
            if model is None:
                return None
            start_utc = _as_utc(model.started_at)
            if end_utc < start_utc:
                end_utc = start_utc
            model.ended_at = end_utc
            model.duration_seconds = max(0, round((end_utc - start_utc).total_seconds()))
            sess.flush()
            return _to_session_record(model)

    def list_sessions(
        self,
        *,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        kind: ActivityKind | None = None,
        category: ActivityCategory | None = None,
        limit: int = 500,
    ) -> list[ActivitySessionRecord]:
        stmt = select(ActivitySessionModel)
        if start_at is not None:
            stmt = stmt.where(ActivitySessionModel.ended_at > _as_utc(start_at))
        if end_at is not None:
            stmt = stmt.where(ActivitySessionModel.started_at < _as_utc(end_at))
        if kind is not None:
            stmt = stmt.where(ActivitySessionModel.kind == kind)
        if category is not None:
            stmt = stmt.where(ActivitySessionModel.category == category)
        stmt = stmt.order_by(ActivitySessionModel.started_at.desc()).limit(max(1, min(limit, 5000)))

        with self._db.session() as sess:
            rows = sess.scalars(stmt).all()
            return [_to_session_record(row) for row in rows]

    def delete_session(self, session_id: str) -> bool:
        with self._db.session() as sess:
            model = sess.get(ActivitySessionModel, session_id)
            if model is None:
                return False
            sess.delete(model)
            return True

    def upsert_rule(
        self,
        *,
        kind: RuleKind,
        pattern: str,
        category: ActivityCategory,
    ) -> ActivityRuleRecord:
        normalized = pattern.strip().lower()[:240]
        if not normalized:
            raise ValueError("Rule pattern must not be empty.")
        now = utc_now()
        with self._db.session() as sess:
            existing = sess.scalar(
                select(ActivityRuleModel).where(
                    ActivityRuleModel.kind == kind,
                    ActivityRuleModel.pattern == normalized,
                )
            )
            if existing is not None:
                existing.category = category
                existing.updated_at = now
                sess.flush()
                return _to_rule_record(existing)

            model = ActivityRuleModel(
                id=str(uuid.uuid4()),
                kind=kind,
                pattern=normalized,
                category=category,
                updated_at=now,
            )
            sess.add(model)
            sess.flush()
            return _to_rule_record(model)

    def list_rules(self) -> list[ActivityRuleRecord]:
        with self._db.session() as sess:
            rows = sess.scalars(
                select(ActivityRuleModel).order_by(
                    ActivityRuleModel.kind.asc(),
                    ActivityRuleModel.pattern.asc(),
                )
            ).all()
            return [_to_rule_record(row) for row in rows]

    def delete_rule(self, rule_id: str) -> bool:
        with self._db.session() as sess:
            model = sess.get(ActivityRuleModel, rule_id)
            if model is None:
                return False
            sess.delete(model)
            return True

    def reclassify_matching(
        self,
        *,
        kind: ActivityKind,
        identifier: str,
        category: ActivityCategory,
    ) -> int:
        normalized = identifier.strip().lower()
        if not normalized:
            return 0
        with self._db.session() as sess:
            rows = sess.scalars(
                select(ActivitySessionModel).where(
                    ActivitySessionModel.kind == kind,
                    ActivitySessionModel.identifier == normalized,
                )
            ).all()
            for row in rows:
                row.category = category
            return len(rows)

    def prune_older_than(self, cutoff: datetime) -> int:
        cutoff_utc = _as_utc(cutoff)
        with self._db.session() as sess:
            result = sess.execute(
                delete(ActivitySessionModel).where(ActivitySessionModel.ended_at < cutoff_utc)
            )
            return int(result.rowcount or 0)  # type: ignore[attr-defined]

    def purge_all(self) -> int:
        with self._db.session() as sess:
            result = sess.execute(delete(ActivitySessionModel))
            return int(result.rowcount or 0)  # type: ignore[attr-defined]
