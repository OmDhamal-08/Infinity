"""Allowlisted tools for activity monitoring, pause control, and offline logging."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field

from infinity.core.tool_registry import Tool, ToolResult
from infinity.monitoring.activity_service import ActivityService
from infinity.monitoring.repository import ActivityCategory


class LogManualActivityParams(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: ActivityCategory = "neutral"
    duration_minutes: int = Field(ge=1, le=1440)
    notes: str = Field(default="", max_length=1000)


class LogManualActivityTool(Tool):
    name = "log_manual_activity"
    description = (
        "Log an offline activity (such as reading, studying, or taking a break) "
        "in local activity history."
    )
    params_model = LogManualActivityParams

    def __init__(self, service: ActivityService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, LogManualActivityParams)
        record = self._service.log_manual_activity(
            title=params.title,
            category=params.category,
            duration_minutes=params.duration_minutes,
            notes=params.notes,
        )
        return ToolResult(
            success=True,
            message=(
                f"Logged {params.duration_minutes} minute(s) of {record.subject} "
                f"({record.category})."
            ),
            data={"session": record.model_dump(mode="json")},
        )


class GetActivitySummaryParams(BaseModel):
    date: dt.date | None = None


def _fmt_minutes(seconds: int) -> str:
    mins = round(seconds / 60)
    if mins < 60:
        return f"{mins} min"
    hours, rem = divmod(mins, 60)
    return f"{hours}h {rem}m" if rem else f"{hours}h"


class GetActivitySummaryTool(Tool):
    name = "get_activity_summary"
    description = "Summarize tracked productive, learning, entertainment, and break time for a day."
    params_model = GetActivitySummaryParams

    def __init__(self, service: ActivityService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, GetActivitySummaryParams)
        summary = self._service.daily_summary(params.date)
        if summary.total_active_seconds == 0:
            msg = f"No activity has been recorded for {summary.date} yet."
        else:
            msg = (
                f"Activity for {summary.date}: "
                f"{_fmt_minutes(summary.productive_seconds)} productive, "
                f"{_fmt_minutes(summary.learning_seconds)} learning, "
                f"{_fmt_minutes(summary.entertainment_seconds)} entertainment, "
                f"{_fmt_minutes(summary.total_active_seconds)} total."
            )
        return ToolResult(
            success=True,
            message=msg,
            data={"summary": summary.model_dump(mode="json")},
        )


class PauseMonitoringParams(BaseModel):
    minutes: int | None = Field(default=None, ge=1, le=720)


class PauseMonitoringTool(Tool):
    name = "pause_monitoring"
    description = "Pause local activity monitoring indefinitely or for a number of minutes."
    params_model = PauseMonitoringParams

    def __init__(self, service: ActivityService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, PauseMonitoringParams)
        status = self._service.pause(minutes=params.minutes)
        if params.minutes:
            msg = f"Paused activity monitoring for {params.minutes} minute(s)."
        else:
            msg = "Paused activity monitoring."
        return ToolResult(
            success=True,
            message=msg,
            data={"status": status.model_dump(mode="json")},
        )


class EmptyMonitoringParams(BaseModel):
    pass


class ResumeMonitoringTool(Tool):
    name = "resume_monitoring"
    description = "Resume local activity monitoring if consent has been granted."
    params_model = EmptyMonitoringParams

    def __init__(self, service: ActivityService) -> None:
        self._service = service

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, EmptyMonitoringParams)
        status = self._service.resume()
        if not status.consent_granted:
            return ToolResult(
                success=False,
                message=(
                    "Activity monitoring requires consent in the Activity screen before starting."
                ),
                data={"status": status.model_dump(mode="json")},
            )
        return ToolResult(
            success=True,
            message="Resumed activity monitoring.",
            data={"status": status.model_dump(mode="json")},
        )
