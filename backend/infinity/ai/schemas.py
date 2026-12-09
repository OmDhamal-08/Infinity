"""Pydantic contracts for Gemini agent planning, execution, and confirmations."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StepExecutionStatus = Literal[
    "executed",
    "awaiting_confirmation",
    "confirmed",
    "rejected",
    "failed",
    "skipped",
]


class PlannedAction(BaseModel):
    """Single allowlisted tool call proposed by the AI planner."""

    step_index: int = Field(ge=0)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    rationale: str = ""
    requires_confirmation: bool = False


class ExecutionStepResult(BaseModel):
    """Verified outcome of one planned action step."""

    step_index: int = Field(ge=0)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: StepExecutionStatus
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class PendingConfirmation(BaseModel):
    """Queued AI action paused for explicit user approval."""

    id: str
    created_at: str
    expires_at: str
    original_prompt: str
    summary: str
    steps: list[PlannedAction]
    current_step_index: int = Field(ge=0)


class AIModelInfo(BaseModel):
    """Gemini model metadata returned by live model discovery."""

    id: str
    display_name: str


class AIKeyView(BaseModel):
    """Non-secret metadata for one Gemini API key stored in Credential Manager."""

    id: str
    label: str
    masked_key: str
    active: bool
    in_cooldown: bool = False


class AIStatus(BaseModel):
    """Current availability, safety policy, and pending confirmation state."""

    enabled: bool
    available: bool
    model: str
    api_key_configured: bool
    active_key_id: str | None = None
    keys: list[AIKeyView] = Field(default_factory=list)
    confirmation_mode: Literal["destructive", "all"]
    privacy_notice_acknowledged: bool
    pending_confirmations: list[PendingConfirmation] = Field(default_factory=list)
    last_error: str | None = None
