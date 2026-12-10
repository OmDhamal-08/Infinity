"""SQLAlchemy 2 ORM models for local tasks and transactional outbox sync."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base for all Infinity SQLite tables."""


class TaskModel(Base):
    """Persisted user task with priority, deadline, completion, and sync metadata."""

    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_status_deleted", "status", "deleted_at"),
        Index("ix_tasks_updated_at", "updated_at"),
        Index("ix_tasks_recurrence_deleted", "recurrence", "deleted_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="todo")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    recurrence: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    recurrence_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sync_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class SyncOutboxModel(Base):
    """Transactional outbox queue for deferred/retryable Supabase synchronization."""

    __tablename__ = "sync_outbox"
    __table_args__ = (Index("ix_sync_outbox_retry", "next_retry_at", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    operation: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class SyncStateModel(Base):
    """Key-value store for cloud sync cursors and active signed-in metadata."""

    __tablename__ = "sync_state"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ActivitySessionModel(Base):
    """Local-only activity tracking segment (foreground app, domain, or manual log)."""

    __tablename__ = "activity_sessions"
    __table_args__ = (
        Index("ix_activity_sessions_started_at", "started_at"),
        Index("ix_activity_sessions_kind_started", "kind", "started_at"),
        Index("ix_activity_sessions_identifier", "identifier"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    subject: Mapped[str] = mapped_column(String(240), nullable=False)
    identifier: Mapped[str] = mapped_column(String(240), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown")
    browser: Mapped[str | None] = mapped_column(String(24), nullable=True)
    window_title: Mapped[str | None] = mapped_column(String(240), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ActivityRuleModel(Base):
    """User-defined category override for an application executable or domain."""

    __tablename__ = "activity_rules"
    __table_args__ = (Index("ix_activity_rules_kind_pattern", "kind", "pattern", unique=True),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    pattern: Mapped[str] = mapped_column(String(240), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
