"""Permission policy and pending confirmation queue for AI-proposed tool calls."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import ValidationError

from infinity.ai.schemas import ExecutionStepResult, PendingConfirmation, PlannedAction
from infinity.core.tool_registry import ToolRegistry

DESTRUCTIVE_TOOLS: frozenset[str] = frozenset({"delete_task", "create_folder"})


@dataclass(frozen=True)
class PermissionDecision:
    """Outcome of validating and evaluating one AI-proposed tool call."""

    allowed: bool
    requires_confirmation: bool
    reason: str = ""
    validated_arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class PendingExecution:
    """Internal queued plan state waiting for explicit user approval."""

    confirmation: PendingConfirmation
    queued_actions: list[PlannedAction]
    prior_results: list[ExecutionStepResult]
    conversation_turns: list[Any]
    expires_at_dt: datetime


class PermissionManager:
    """Evaluates AI tool calls against allowlist, schemas, and confirmation policy."""

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        confirmation_mode: Literal["destructive", "all"] = "destructive",
        confirmation_ttl_s: int = 180,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._registry = registry
        self._confirmation_mode: Literal["destructive", "all"] = confirmation_mode
        self._ttl_s = confirmation_ttl_s
        self._now = now or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._pending: dict[str, PendingExecution] = {}

    @property
    def confirmation_mode(self) -> Literal["destructive", "all"]:
        with self._lock:
            return self._confirmation_mode

    def set_confirmation_mode(self, mode: Literal["destructive", "all"]) -> None:
        with self._lock:
            self._confirmation_mode = mode

    def evaluate(self, tool_name: str, raw_arguments: dict[str, Any] | None) -> PermissionDecision:
        """Validate tool existence and parameters, then determine confirmation need."""
        tool = self._registry.get(tool_name)
        if tool is None:
            return PermissionDecision(
                allowed=False,
                requires_confirmation=False,
                reason=f"Tool '{tool_name}' is not in the allowlisted registry.",
            )

        try:
            validated = tool.params_model.model_validate(raw_arguments or {})
        except ValidationError as exc:
            first = exc.errors()[0]["msg"] if exc.errors() else "invalid input"
            return PermissionDecision(
                allowed=False,
                requires_confirmation=False,
                reason=f"Invalid parameters for '{tool_name}': {first}",
            )

        mode = self.confirmation_mode
        needs_confirm = (
            mode == "all" or tool.requires_confirmation or tool_name in DESTRUCTIVE_TOOLS
        )
        reason = (
            f"Action '{tool_name}' requires your confirmation before running."
            if needs_confirm
            else ""
        )
        return PermissionDecision(
            allowed=True,
            requires_confirmation=needs_confirm,
            reason=reason,
            validated_arguments=validated.model_dump(mode="json"),
        )

    def _prune_expired_locked(self, ref_now: datetime) -> None:
        expired = [cid for cid, entry in self._pending.items() if entry.expires_at_dt <= ref_now]
        for cid in expired:
            del self._pending[cid]

    def create_pending(
        self,
        *,
        original_prompt: str,
        summary: str,
        queued_actions: list[PlannedAction],
        current_step_index: int,
        prior_results: list[ExecutionStepResult],
        conversation_turns: list[Any],
    ) -> PendingConfirmation:
        """Store a paused multi-step plan and return its public PendingConfirmation."""
        now = self._now()
        expires = now + timedelta(seconds=self._ttl_s)
        confirmation = PendingConfirmation(
            id=uuid.uuid4().hex[:10],
            created_at=now.isoformat(),
            expires_at=expires.isoformat(),
            original_prompt=original_prompt,
            summary=summary,
            steps=queued_actions,
            current_step_index=current_step_index,
        )
        entry = PendingExecution(
            confirmation=confirmation,
            queued_actions=queued_actions,
            prior_results=prior_results,
            conversation_turns=conversation_turns,
            expires_at_dt=expires,
        )
        with self._lock:
            self._prune_expired_locked(now)
            self._pending[confirmation.id] = entry
        return confirmation

    def list_pending(self) -> list[PendingConfirmation]:
        """Return all non-expired pending confirmations in creation order."""
        now = self._now()
        with self._lock:
            self._prune_expired_locked(now)
            return [entry.confirmation for entry in self._pending.values()]

    def pop_pending(self, confirmation_id: str) -> PendingExecution | None:
        """Remove and return a pending confirmation if still active."""
        now = self._now()
        with self._lock:
            self._prune_expired_locked(now)
            return self._pending.pop(confirmation_id, None)

    def clear_pending(self) -> None:
        with self._lock:
            self._pending.clear()
