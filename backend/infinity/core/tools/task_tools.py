"""Allowlisted tools exposing task CRUD operations for voice, CLI, and Gemini."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from infinity.core.tool_registry import Tool, ToolResult
from infinity.database.task_repository import (
    TaskCategory,
    TaskPriority,
    TaskRecurrence,
    TaskStatus,
)
from infinity.productivity.task_service import TaskService


class CreateTaskParams(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=2000)
    priority: TaskPriority = "medium"
    category: TaskCategory = "other"
    recurrence: TaskRecurrence = "none"
    due_at: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)


class CreateTaskTool(Tool):
    name = "create_task"
    description = "Create a one-time or daily recurring task in the local SQLite task list."
    params_model = CreateTaskParams

    def __init__(self, service: TaskService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, CreateTaskParams)
        record = self._service.create_task(
            title=params.title,
            description=params.description,
            priority=params.priority,
            category=params.category,
            recurrence=params.recurrence,
            due_at=params.due_at,
            estimated_minutes=params.estimated_minutes,
        )
        prefix = "Added daily task" if record.recurrence == "daily" else "Added task"
        return ToolResult(
            success=True,
            message=f"{prefix}: {record.title}.",
            data={"task": record.model_dump(mode="json")},
        )


class ListTasksParams(BaseModel):
    status: TaskStatus | None = None
    recurrence: TaskRecurrence | None = None
    pending_only: bool = False


class ListTasksTool(Tool):
    name = "list_tasks"
    description = "List current tasks and completion summary."
    params_model = ListTasksParams

    def __init__(self, service: TaskService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, ListTasksParams)
        tasks = self._service.list_tasks(status=params.status, recurrence=params.recurrence)
        if params.pending_only and params.status is None:
            tasks = [t for t in tasks if t.status != "done"]

        summary = self._service.summary()
        if not tasks:
            msg = (
                "You have no pending tasks." if params.pending_only else "Your task list is empty."
            )
        else:
            preview = ", ".join(t.title for t in tasks[:3])
            extra = f" and {len(tasks) - 3} more" if len(tasks) > 3 else ""
            msg = f"You have {len(tasks)} task(s): {preview}{extra}."

        return ToolResult(
            success=True,
            message=msg,
            data={
                "tasks": [t.model_dump(mode="json") for t in tasks],
                "summary": summary.model_dump(),
            },
        )


class TaskTargetParams(BaseModel):
    task: str = Field(min_length=1)


class CompleteTaskTool(Tool):
    name = "complete_task"
    description = "Mark a task as completed by ID or title."
    params_model = TaskTargetParams

    def __init__(self, service: TaskService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, TaskTargetParams)
        updated = self._service.complete_task(params.task)
        if updated is None:
            return ToolResult(
                success=False,
                message=f"I couldn't find an active task matching '{params.task}'.",
            )
        return ToolResult(
            success=True,
            message=f"Marked '{updated.title}' as done.",
            data={"task": updated.model_dump(mode="json")},
        )


class DeleteTaskTool(Tool):
    name = "delete_task"
    description = "Soft-delete a task by ID or title."
    params_model = TaskTargetParams

    def __init__(self, service: TaskService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, TaskTargetParams)
        deleted = self._service.delete_task(params.task)
        if deleted is None:
            return ToolResult(
                success=False,
                message=f"I couldn't find an active task matching '{params.task}'.",
            )
        return ToolResult(
            success=True,
            message=f"Removed task '{deleted.title}'.",
            data={"task": deleted.model_dump(mode="json")},
        )
