"""SQLAlchemy repository for tasks, transactional outbox queueing, and sync cursors."""

from __future__ import annotations

import difflib
import json
import uuid
from datetime import UTC, date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select

from infinity.database.engine import DatabaseManager
from infinity.database.models import SyncOutboxModel, SyncStateModel, TaskModel, utc_now

TaskStatus = Literal["todo", "in_progress", "done"]
TaskPriority = Literal["low", "medium", "high", "urgent"]
TaskCategory = Literal["work", "study", "coding", "personal", "health", "other"]
TaskRecurrence = Literal["none", "daily"]


def local_today() -> date:
    """Return the current calendar date in the user's local timezone."""
    return datetime.now().astimezone().date()


def _shift_due_to_local_date(due_at: datetime, target_date: date) -> datetime:
    local_due = _as_utc(due_at)
    assert local_due is not None
    wall = local_due.astimezone()
    shifted_local = datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        wall.hour,
        wall.minute,
        wall.second,
        wall.microsecond,
    )
    return shifted_local.astimezone(UTC)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _iso_or_none(dt: datetime | None) -> str | None:
    utc = _as_utc(dt)
    return utc.isoformat() if utc is not None else None


class TaskRecord(BaseModel):
    """Typed domain view of a persisted task."""

    id: str
    title: str
    description: str = ""
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    category: TaskCategory = "other"
    recurrence: TaskRecurrence = "none"
    recurrence_date: str | None = None
    due_at: datetime | None = None
    estimated_minutes: int | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    sync_version: int = 1


class OutboxItem(BaseModel):
    """Queued synchronization operation awaiting cloud push."""

    id: int
    entity_type: str
    entity_id: str
    operation: Literal["upsert", "delete"]
    payload: dict[str, Any] = Field(default_factory=dict)
    attempts: int
    last_error: str | None = None
    next_retry_at: datetime | None = None
    created_at: datetime


def _to_record(model: TaskModel) -> TaskRecord:
    return TaskRecord(
        id=model.id,
        title=model.title,
        description=model.description,
        status=model.status,  # type: ignore[arg-type]
        priority=model.priority,  # type: ignore[arg-type]
        category=model.category,  # type: ignore[arg-type]
        recurrence=model.recurrence,  # type: ignore[arg-type]
        recurrence_date=model.recurrence_date,
        due_at=_as_utc(model.due_at),
        estimated_minutes=model.estimated_minutes,
        completed_at=_as_utc(model.completed_at),
        created_at=_as_utc(model.created_at) or utc_now(),
        updated_at=_as_utc(model.updated_at) or utc_now(),
        deleted_at=_as_utc(model.deleted_at),
        sync_version=model.sync_version,
    )


def _task_sync_payload(model: TaskModel) -> dict[str, Any]:
    return {
        "id": model.id,
        "title": model.title,
        "description": model.description,
        "status": model.status,
        "priority": model.priority,
        "category": model.category,
        "recurrence": model.recurrence,
        "recurrence_date": model.recurrence_date,
        "due_at": _iso_or_none(model.due_at),
        "estimated_minutes": model.estimated_minutes,
        "completed_at": _iso_or_none(model.completed_at),
        "created_at": _iso_or_none(model.created_at),
        "updated_at": _iso_or_none(model.updated_at),
        "deleted_at": _iso_or_none(model.deleted_at),
        "sync_version": model.sync_version,
    }


def _enqueue_task_outbox(
    session: Any,
    model: TaskModel,
    *,
    operation: Literal["upsert", "delete"],
) -> None:
    # Coalesce repeated pending updates for the same task so offline edits push cleanly once.
    session.execute(
        delete(SyncOutboxModel).where(
            SyncOutboxModel.entity_type == "task",
            SyncOutboxModel.entity_id == model.id,
        )
    )
    session.add(
        SyncOutboxModel(
            entity_type="task",
            entity_id=model.id,
            operation=operation,
            payload_json=json.dumps(_task_sync_payload(model)),
            attempts=0,
            created_at=utc_now(),
        )
    )


class TaskRepository:
    """Encapsulates all SQLite queries and transactional outbox operations for tasks."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def create(
        self,
        *,
        title: str,
        description: str = "",
        status: TaskStatus = "todo",
        priority: TaskPriority = "medium",
        category: TaskCategory = "other",
        recurrence: TaskRecurrence = "none",
        recurrence_date: str | None = None,
        due_at: datetime | None = None,
        estimated_minutes: int | None = None,
        enqueue_sync: bool = True,
    ) -> TaskRecord:
        now = utc_now()
        completed_at = now if status == "done" else None
        active_rec_date = (
            (recurrence_date or local_today().isoformat()) if recurrence == "daily" else None
        )
        model = TaskModel(
            id=str(uuid.uuid4()),
            title=title.strip(),
            description=description.strip(),
            status=status,
            priority=priority,
            category=category,
            recurrence=recurrence,
            recurrence_date=active_rec_date,
            due_at=_as_utc(due_at),
            estimated_minutes=estimated_minutes,
            completed_at=completed_at,
            created_at=now,
            updated_at=now,
            deleted_at=None,
            sync_version=1,
        )
        with self._db.session() as session:
            session.add(model)
            if enqueue_sync:
                _enqueue_task_outbox(session, model, operation="upsert")
            session.flush()
            return _to_record(model)

    def get_by_id(self, task_id: str, *, include_deleted: bool = False) -> TaskRecord | None:
        with self._db.session() as session:
            stmt = select(TaskModel).where(TaskModel.id == task_id)
            if not include_deleted:
                stmt = stmt.where(TaskModel.deleted_at.is_(None))
            model = session.execute(stmt).scalar_one_or_none()
            return _to_record(model) if model is not None else None

    def list_tasks(
        self,
        *,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        category: TaskCategory | None = None,
        recurrence: TaskRecurrence | None = None,
        search: str | None = None,
        include_deleted: bool = False,
    ) -> list[TaskRecord]:
        with self._db.session() as session:
            stmt = select(TaskModel)
            if not include_deleted:
                stmt = stmt.where(TaskModel.deleted_at.is_(None))
            if status is not None:
                stmt = stmt.where(TaskModel.status == status)
            if priority is not None:
                stmt = stmt.where(TaskModel.priority == priority)
            if category is not None:
                stmt = stmt.where(TaskModel.category == category)
            if recurrence is not None:
                stmt = stmt.where(TaskModel.recurrence == recurrence)
            if search and search.strip():
                needle = f"%{search.strip().lower()}%"
                stmt = stmt.where(
                    func.lower(TaskModel.title).like(needle)
                    | func.lower(TaskModel.description).like(needle)
                )
            stmt = stmt.order_by(TaskModel.created_at.desc())
            rows = session.execute(stmt).scalars().all()
            return [_to_record(row) for row in rows]

    def find_by_title(self, query: str) -> TaskRecord | None:
        """Resolve an active task by exact, substring, or fuzzy title match."""
        key = " ".join(query.strip().lower().split())
        if not key:
            return None
        tasks = self.list_tasks()
        if not tasks:
            return None

        for task in tasks:
            if " ".join(task.title.lower().split()) == key:
                return task

        substr_hits = [t for t in tasks if key in t.title.lower()]
        if len(substr_hits) == 1:
            return substr_hits[0]

        titles = {t.title.lower(): t for t in tasks}
        matches = difflib.get_close_matches(key, list(titles.keys()), n=1, cutoff=0.68)
        return titles[matches[0]] if matches else None

    def update(
        self,
        task_id: str,
        *,
        title: str | None = None,
        description: str | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        category: TaskCategory | None = None,
        recurrence: TaskRecurrence | None = None,
        due_at: datetime | None = None,
        clear_due_at: bool = False,
        estimated_minutes: int | None = None,
        clear_estimated_minutes: bool = False,
        enqueue_sync: bool = True,
    ) -> TaskRecord | None:
        with self._db.session() as session:
            model = session.execute(
                select(TaskModel).where(TaskModel.id == task_id, TaskModel.deleted_at.is_(None))
            ).scalar_one_or_none()
            if model is None:
                return None

            if title is not None:
                model.title = title.strip()
            if description is not None:
                model.description = description.strip()
            if status is not None:
                prev_status = model.status
                model.status = status
                if status == "done" and prev_status != "done":
                    model.completed_at = utc_now()
                elif status != "done":
                    model.completed_at = None
            if priority is not None:
                model.priority = priority
            if category is not None:
                model.category = category
            if recurrence is not None:
                model.recurrence = recurrence
                if recurrence == "daily":
                    if model.recurrence_date is None:
                        model.recurrence_date = local_today().isoformat()
                else:
                    model.recurrence_date = None
            if clear_due_at:
                model.due_at = None
            elif due_at is not None:
                model.due_at = _as_utc(due_at)
            if clear_estimated_minutes:
                model.estimated_minutes = None
            elif estimated_minutes is not None:
                model.estimated_minutes = estimated_minutes

            model.updated_at = utc_now()
            model.sync_version += 1

            if enqueue_sync:
                _enqueue_task_outbox(session, model, operation="upsert")
            session.flush()
            return _to_record(model)

    def rollover_daily_tasks(
        self,
        *,
        today: date | None = None,
        enqueue_sync: bool = True,
    ) -> int:
        """Reset daily recurring tasks whose active local date precedes today."""
        target_day = today or local_today()
        today_str = target_day.isoformat()
        with self._db.session() as session:
            rows = (
                session.execute(
                    select(TaskModel).where(
                        TaskModel.deleted_at.is_(None),
                        TaskModel.recurrence == "daily",
                        TaskModel.recurrence_date.is_(None)
                        | (TaskModel.recurrence_date < today_str),
                    )
                )
                .scalars()
                .all()
            )
            if not rows:
                return 0

            now = utc_now()
            for model in rows:
                model.status = "todo"
                model.completed_at = None
                model.recurrence_date = today_str
                if model.due_at is not None:
                    model.due_at = _shift_due_to_local_date(model.due_at, target_day)
                model.updated_at = now
                model.sync_version += 1
                if enqueue_sync:
                    _enqueue_task_outbox(session, model, operation="upsert")
            return len(rows)

    def soft_delete(self, task_id: str, *, enqueue_sync: bool = True) -> bool:
        with self._db.session() as session:
            model = session.execute(
                select(TaskModel).where(TaskModel.id == task_id, TaskModel.deleted_at.is_(None))
            ).scalar_one_or_none()
            if model is None:
                return False

            now = utc_now()
            model.deleted_at = now
            model.updated_at = now
            model.sync_version += 1
            if enqueue_sync:
                _enqueue_task_outbox(session, model, operation="delete")
            return True

    def purge_all(self) -> int:
        """Permanently delete all local tasks, outbox rows, and sync cursor metadata."""
        with self._db.session() as session:
            count = session.execute(select(func.count(TaskModel.id))).scalar_one()
            session.execute(delete(SyncOutboxModel))
            session.execute(delete(SyncStateModel))
            session.execute(delete(TaskModel))
            return int(count or 0)

    def count_pending_outbox(self) -> int:
        with self._db.session() as session:
            count = session.execute(select(func.count(SyncOutboxModel.id))).scalar_one()
            return int(count or 0)

    def list_due_outbox(self, *, now: datetime | None = None, limit: int = 100) -> list[OutboxItem]:
        cutoff = _as_utc(now) or utc_now()
        with self._db.session() as session:
            stmt = (
                select(SyncOutboxModel)
                .where(
                    SyncOutboxModel.next_retry_at.is_(None)
                    | (SyncOutboxModel.next_retry_at <= cutoff)
                )
                .order_by(SyncOutboxModel.id.asc())
                .limit(limit)
            )
            rows = session.execute(stmt).scalars().all()
            return [
                OutboxItem(
                    id=row.id,
                    entity_type=row.entity_type,
                    entity_id=row.entity_id,
                    operation=row.operation,  # type: ignore[arg-type]
                    payload=json.loads(row.payload_json),
                    attempts=row.attempts,
                    last_error=row.last_error,
                    next_retry_at=_as_utc(row.next_retry_at),
                    created_at=_as_utc(row.created_at) or utc_now(),
                )
                for row in rows
            ]

    def mark_outbox_succeeded(self, outbox_ids: list[int]) -> None:
        if not outbox_ids:
            return
        with self._db.session() as session:
            session.execute(delete(SyncOutboxModel).where(SyncOutboxModel.id.in_(outbox_ids)))

    def mark_outbox_failed(
        self,
        outbox_ids: list[int],
        *,
        error: str,
        next_retry_at: datetime,
    ) -> None:
        if not outbox_ids:
            return
        with self._db.session() as session:
            rows = (
                session.execute(select(SyncOutboxModel).where(SyncOutboxModel.id.in_(outbox_ids)))
                .scalars()
                .all()
            )
            for row in rows:
                row.attempts += 1
                row.last_error = error[:500]
                row.next_retry_at = _as_utc(next_retry_at)

    def enqueue_unsynced_backfill(self) -> int:
        """Queue all current tasks lacking a pending outbox item (used on first cloud sign-in)."""
        with self._db.session() as session:
            existing_ids = set(
                session.execute(
                    select(SyncOutboxModel.entity_id).where(SyncOutboxModel.entity_type == "task")
                )
                .scalars()
                .all()
            )
            tasks = session.execute(select(TaskModel)).scalars().all()
            added = 0
            for model in tasks:
                if model.id in existing_ids:
                    continue
                op: Literal["upsert", "delete"] = "delete" if model.deleted_at else "upsert"
                session.add(
                    SyncOutboxModel(
                        entity_type="task",
                        entity_id=model.id,
                        operation=op,
                        payload_json=json.dumps(_task_sync_payload(model)),
                        attempts=0,
                        created_at=utc_now(),
                    )
                )
                added += 1
            return added

    def apply_remote_tasks(self, remote_rows: list[dict[str, Any]]) -> int:
        """Merge pulled Supabase rows into local SQLite via last-write-wins without re-queuing."""
        if not remote_rows:
            return 0
        applied = 0
        with self._db.session() as session:
            for row in remote_rows:
                task_id = str(row["id"])
                remote_updated = _parse_dt(row.get("updated_at")) or utc_now()
                local = session.execute(
                    select(TaskModel).where(TaskModel.id == task_id)
                ).scalar_one_or_none()

                if local is not None:
                    local_updated = _as_utc(local.updated_at) or datetime.min.replace(tzinfo=UTC)
                    if remote_updated < local_updated:
                        continue
                    if (
                        remote_updated == local_updated
                        and int(row.get("sync_version", 1)) <= local.sync_version
                    ):
                        continue

                if local is None:
                    local = TaskModel(id=task_id)
                    session.add(local)

                local.title = str(row["title"])
                local.description = str(row.get("description") or "")
                local.status = str(row.get("status") or "todo")
                local.priority = str(row.get("priority") or "medium")
                local.category = str(row.get("category") or "other")
                raw_rec = str(row.get("recurrence") or "none")
                local.recurrence = raw_rec if raw_rec in ("none", "daily") else "none"
                raw_rec_date = row.get("recurrence_date")
                local.recurrence_date = (
                    str(raw_rec_date) if isinstance(raw_rec_date, str) and raw_rec_date else None
                )
                local.due_at = _parse_dt(row.get("due_at"))
                est = row.get("estimated_minutes")
                local.estimated_minutes = int(est) if est is not None else None
                local.completed_at = _parse_dt(row.get("completed_at"))
                local.created_at = _parse_dt(row.get("created_at")) or remote_updated
                local.updated_at = remote_updated
                local.deleted_at = _parse_dt(row.get("deleted_at"))
                local.sync_version = int(row.get("sync_version") or 1)
                applied += 1
        return applied

    def get_sync_state(self, key: str) -> str | None:
        with self._db.session() as session:
            row = session.execute(
                select(SyncStateModel).where(SyncStateModel.key == key)
            ).scalar_one_or_none()
            return row.value if row is not None else None

    def set_sync_state(self, key: str, value: str) -> None:
        with self._db.session() as session:
            row = session.execute(
                select(SyncStateModel).where(SyncStateModel.key == key)
            ).scalar_one_or_none()
            if row is None:
                session.add(SyncStateModel(key=key, value=value, updated_at=utc_now()))
            else:
                row.value = value
                row.updated_at = utc_now()

    def clear_sync_state(self, *keys: str) -> None:
        with self._db.session() as session:
            if keys:
                session.execute(delete(SyncStateModel).where(SyncStateModel.key.in_(keys)))
            else:
                session.execute(delete(SyncStateModel))


def _parse_dt(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return _as_utc(raw)
    if isinstance(raw, str) and raw.strip():
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        return _as_utc(parsed)
    return None
