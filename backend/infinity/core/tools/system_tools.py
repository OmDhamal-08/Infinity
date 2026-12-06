"""Local system information tools (current time and date)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from pydantic import BaseModel

from infinity.core.tool_registry import Tool, ToolResult


class EmptyParams(BaseModel):
    """Parameter model for tools that accept no arguments."""


class GetTimeTool(Tool):
    """Return the local current time in a natural spoken format."""

    name = "get_time"
    description = "Get the current local time."
    params_model = EmptyParams

    def __init__(self, now: Callable[[], datetime] = datetime.now) -> None:
        self._now = now

    def execute(self, params: BaseModel) -> ToolResult:
        del params
        current = self._now()
        hour = current.hour % 12 or 12
        period = "AM" if current.hour < 12 else "PM"
        formatted = f"{hour}:{current.minute:02d} {period}"
        return ToolResult(
            success=True,
            message=f"It's {formatted}.",
            data={"time": formatted},
        )


class GetDateTool(Tool):
    """Return the local current date in a natural spoken format."""

    name = "get_date"
    description = "Get today's local date."
    params_model = EmptyParams

    def __init__(self, now: Callable[[], datetime] = datetime.now) -> None:
        self._now = now

    def execute(self, params: BaseModel) -> ToolResult:
        del params
        current = self._now()
        formatted = f"{current.strftime('%A')}, {current.strftime('%B')} {current.day}"
        return ToolResult(
            success=True,
            message=f"Today is {formatted}.",
            data={"date": current.date().isoformat()},
        )
