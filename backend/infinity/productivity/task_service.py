"""Task management domain service with completion analytics and EventBus updates."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, date, datetime

from pydantic import BaseModel

from infinity.core.events import TASKS_UPDATED, EventBus
from infinity.database.models import utc_now
from infinity.database.task_repository import (
    TaskCategory,
    TaskPriority,
    TaskRecord,
    TaskRecurrence,
    TaskRepository,
    TaskStatus,
    local_today,
)


class TaskSummary(BaseModel):
    """Aggregated task progress and priority breakdown."""

    total: int
    todo: int
    in_progress: int
    completed: int
    pending: int
    overdue: int
    completion_pct: float
    by_priority: dict[TaskPriority, int]


class TaskService:
    """Orchestrates task lifecycle, validation, summaries, and change events."""

    def __init__(
        self,
        repo: TaskRepository,
        events: EventBus,
        *,
        should_enqueue_sync: Callable[[], bool] | None = None,
    ) -> None:
        self._repo = repo
        self._events = events
        self._should_enqueue_sync = should_enqueue_sync or (lambda: False)
        self._lock = threading.RLock()
        self._last_rollover_date: date | None = None

    def rollover_daily_tasks(
        self,
        *,
        today: date | None = None,
        notify: bool = True,
    ) -> int:
        """Reset daily tasks once per local calendar day and notify listeners if changed."""
        target_day = today or local_today()
        with self._lock:
            if today is None and self._last_rollover_date == target_day:
                return 0
            count = self._repo.rollover_daily_tasks(
                today=target_day,
                enqueue_sync=self._should_enqueue_sync(),
            )
            self._last_rollover_date = target_day
        if notify and count > 0:
            self._publish_updated(action="rolled_over", task_id=None)
        return count

    def list_tasks(
        self,
        *,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        category: TaskCategory | None = None,
        recurrence: TaskRecurrence | None = None,
        search: str | None = None,
    ) -> list[TaskRecord]:
        self.rollover_daily_tasks()
        return self._repo.list_tasks(
            status=status,
            priority=priority,
            category=category,
            recurrence=recurrence,
            search=search,
        )

    def get_task(self, task_id: str) -> TaskRecord | None:
        return self._repo.get_by_id(task_id)

    def resolve_task(self, id_or_title: str) -> TaskRecord | None:
        direct = self._repo.get_by_id(id_or_title.strip())
        if direct is not None:
            return direct
        return self._repo.find_by_title(id_or_title)

    def summary(self, *, now: datetime | None = None) -> TaskSummary:
        self.rollover_daily_tasks()
        tasks = self._repo.list_tasks()
        total = len(tasks)
        todo = sum(1 for t in tasks if t.status == "todo")
        in_progress = sum(1 for t in tasks if t.status == "in_progress")
        completed = sum(1 for t in tasks if t.status == "done")
        pending = todo + in_progress

        ref_now = now if now is not None else utc_now()
        if ref_now.tzinfo is None:
            ref_now = ref_now.replace(tzinfo=UTC)

        overdue = sum(
            1 for t in tasks if t.status != "done" and t.due_at is not None and t.due_at < ref_now
        )
        completion_pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
        by_priority: dict[TaskPriority, int] = {
            "urgent": sum(1 for t in tasks if t.status != "done" and t.priority == "urgent"),
            "high": sum(1 for t in tasks if t.status != "done" and t.priority == "high"),
            "medium": sum(1 for t in tasks if t.status != "done" and t.priority == "medium"),
            "low": sum(1 for t in tasks if t.status != "done" and t.priority == "low"),
        }
        return TaskSummary(
            total=total,
            todo=todo,
            in_progress=in_progress,
            completed=completed,
            pending=pending,
            overdue=overdue,
            completion_pct=completion_pct,
            by_priority=by_priority,
        )

    def create_task(
        self,
        *,
        title: str,
        description: str = "",
        status: TaskStatus = "todo",
        priority: TaskPriority = "medium",
        category: TaskCategory = "other",
        recurrence: TaskRecurrence = "none",
        due_at: datetime | None = None,
        estimated_minutes: int | None = None,
    ) -> TaskRecord:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Task title must not be empty.")
        record = self._repo.create(
            title=clean_title,
            description=description,
            status=status,
            priority=priority,
            category=category,
            recurrence=recurrence,
            due_at=due_at,
            estimated_minutes=estimated_minutes,
            enqueue_sync=self._should_enqueue_sync(),
        )
        self._publish_updated(action="created", task_id=record.id)
        return record

    def update_task(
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
    ) -> TaskRecord | None:
        if title is not None and not title.strip():
            raise ValueError("Task title must not be empty.")
        record = self._repo.update(
            task_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            category=category,
            recurrence=recurrence,
            due_at=due_at,
            clear_due_at=clear_due_at,
            estimated_minutes=estimated_minutes,
            clear_estimated_minutes=clear_estimated_minutes,
            enqueue_sync=self._should_enqueue_sync(),
        )
        if record is not None:
            self._publish_updated(action="updated", task_id=record.id)
        return record

    def complete_task(self, id_or_title: str) -> TaskRecord | None:
        target = self.resolve_task(id_or_title)
        if target is None:
            return None
        return self.update_task(target.id, status="done")

    def reopen_task(self, id_or_title: str) -> TaskRecord | None:
        target = self.resolve_task(id_or_title)
        if target is None:
            return None
        return self.update_task(target.id, status="todo")

    def delete_task(self, id_or_title: str) -> TaskRecord | None:
        target = self.resolve_task(id_or_title)
        if target is None:
            return None
        deleted = self._repo.soft_delete(target.id, enqueue_sync=self._should_enqueue_sync())
        if deleted:
            self._publish_updated(action="deleted", task_id=target.id)
            return target
        return None

    def notify_changed(self, *, action: str = "synced") -> None:
        if action == "synced":
            with self._lock:
                self._last_rollover_date = None
            self.rollover_daily_tasks(notify=False)
        self._publish_updated(action=action, task_id=None)

    def _publish_updated(self, *, action: str, task_id: str | None) -> None:
        self._events.publish(
            TASKS_UPDATED,
            {
                "action": action,
                "task_id": task_id,
                "summary": self.summary().model_dump(),
            },
        )
