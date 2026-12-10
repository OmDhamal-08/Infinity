"""Planner, permission-gated executor, and verifier for Gemini tool calling."""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable
from typing import Any, TypeVar

from infinity.ai.context_builder import ContextBuilder
from infinity.ai.credentials import GeminiKeyStore, KeyEntry
from infinity.ai.gemini_client import (
    AIProviderError,
    GeminiProvider,
    GoogleGenAIClient,
    ProviderTurn,
    ToolResultTurn,
)
from infinity.ai.permissions import PermissionManager
from infinity.ai.schemas import AIModelInfo, AIStatus, ExecutionStepResult, PlannedAction
from infinity.config.settings import AISettings
from infinity.core.events import (
    AI_CONFIRMATION_REQUIRED,
    AI_CONFIRMATION_RESOLVED,
    AI_PLAN_COMPLETED,
    EventBus,
)
from infinity.core.intents import CommandResult
from infinity.core.tool_registry import ToolRegistry

logger = logging.getLogger("infinity.ai.orchestrator")

_MAX_MODEL_TURNS = 4
_COOLDOWN_RATE_LIMIT_S = 60
_COOLDOWN_AUTH_ERROR_S = 300
_QUERY_TOOLS = frozenset({"get_time", "get_date", "list_tasks", "get_activity_summary"})
_T = TypeVar("_T")
_APPROVE_PHRASES = frozenset(
    {
        "yes",
        "y",
        "confirm",
        "confirm it",
        "approve",
        "approved",
        "approve it",
        "proceed",
        "go ahead",
        "do it",
    }
)
_REJECT_PHRASES = frozenset(
    {
        "no",
        "n",
        "cancel",
        "cancel it",
        "abort",
        "reject",
        "stop",
        "never mind",
        "nevermind",
    }
)
_APPROVE_ALL_PHRASES = frozenset({"confirm all", "approve all", "yes all"})
_REJECT_ALL_PHRASES = frozenset({"cancel all", "reject all", "abort all"})
_REPLY_LEADINS = ("ok", "okay", "please", "yes", "yeah")


def _norm_reply(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", text.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for prefix in _REPLY_LEADINS:
        if cleaned.startswith(prefix + " ") and cleaned != prefix:
            remainder = cleaned[len(prefix) + 1 :].strip()
            if (
                remainder in _APPROVE_PHRASES
                or remainder in _REJECT_PHRASES
                or remainder in _APPROVE_ALL_PHRASES
                or remainder in _REJECT_ALL_PHRASES
            ):
                return remainder
    return cleaned


def is_confirmation_reply(text: str) -> bool:
    """Return True if text is an unambiguous confirmation or cancellation reply."""
    normalized = _norm_reply(text)
    return (
        normalized in _APPROVE_PHRASES
        or normalized in _REJECT_PHRASES
        or normalized in _APPROVE_ALL_PHRASES
        or normalized in _REJECT_ALL_PHRASES
    )


def _format_action_summary(action: PlannedAction) -> str:
    if action.rationale.strip():
        return action.rationale.strip()
    if not action.arguments:
        return action.tool_name
    args_preview = ", ".join(f"{k}={v!r}" for k, v in action.arguments.items())
    return f"{action.tool_name}({args_preview})"


def _summarize_steps(results: list[ExecutionStepResult]) -> tuple[bool, str]:
    if not results:
        return False, "No actions were executed."
    all_ok = all(r.success for r in results)
    messages = [r.message.strip() for r in results if r.message.strip()]
    summary = " ".join(messages) if messages else "Completed requested actions."
    return all_ok, summary


class AgentOrchestrator:
    """Coordinates Gemini planning, PermissionManager confirmations, and verification."""

    def __init__(
        self,
        *,
        settings: AISettings,
        registry: ToolRegistry,
        events: EventBus,
        context_builder: ContextBuilder,
        key_store: GeminiKeyStore,
        permissions: PermissionManager | None = None,
        provider: GeminiProvider | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._settings = settings
        self._registry = registry
        self._events = events
        self._context_builder = context_builder
        self._key_store = key_store
        self._permissions = (
            permissions
            if permissions is not None
            else PermissionManager(registry, confirmation_mode=settings.confirmation_mode)
        )
        self._provider: GeminiProvider = provider if provider is not None else GoogleGenAIClient()
        self._last_error: str | None = None

    @property
    def permissions(self) -> PermissionManager:
        return self._permissions

    def update_settings(self, settings: AISettings) -> None:
        with self._lock:
            self._settings = settings
        self._permissions.set_confirmation_mode(settings.confirmation_mode)

    def is_ready(self) -> bool:
        with self._lock:
            enabled = self._settings.enabled
        return enabled and self._key_store.has_api_key()

    def clear_error(self) -> None:
        with self._lock:
            self._last_error = None

    def _call_with_failover(self, call: Callable[[KeyEntry], _T]) -> _T:
        """Execute a Gemini call using the sticky active key, failing over on 429/auth errors."""
        candidates = self._key_store.candidate_entries()
        if not candidates:
            raise AIProviderError("No Gemini API key is configured in Settings.")

        last_exc: AIProviderError | None = None
        for idx, entry in enumerate(candidates):
            try:
                return call(entry)
            except AIProviderError as exc:
                last_exc = exc
                if not exc.retryable_with_next_key:
                    raise
                cooldown_s = (
                    _COOLDOWN_AUTH_ERROR_S
                    if exc.status_code in {401, 403}
                    else _COOLDOWN_RATE_LIMIT_S
                )
                self._key_store.mark_cooldown_and_pin_next(entry.id, cooldown_s=cooldown_s)
                if idx + 1 < len(candidates):
                    logger.info(
                        "Gemini key '%s' failed (%s); failing over to backup key '%s'.",
                        entry.label,
                        exc.status_code,
                        candidates[idx + 1].label,
                    )
        assert last_exc is not None
        raise last_exc

    def status(self) -> AIStatus:
        with self._lock:
            cfg = self._settings
            last_error = self._last_error
        active_id, key_views = self._key_store.list_key_views()
        has_key = bool(key_views)
        return AIStatus(
            enabled=cfg.enabled,
            available=cfg.enabled and has_key,
            model=cfg.model,
            api_key_configured=has_key,
            active_key_id=active_id,
            keys=key_views,
            confirmation_mode=cfg.confirmation_mode,
            privacy_notice_acknowledged=cfg.privacy_notice_acknowledged,
            pending_confirmations=self._permissions.list_pending(),
            last_error=last_error,
        )

    def list_models(self) -> list[AIModelInfo]:
        if not self._key_store.has_api_key():
            raise ValueError("Save a Gemini API key in Settings before listing models.")
        with self._lock:
            cfg = self._settings
        return self._call_with_failover(
            lambda entry: self._provider.list_models(
                api_key=entry.api_key,
                timeout_s=cfg.timeout_s,
            )
        )

    def test_connection(self) -> tuple[bool, str]:
        if not self._key_store.has_api_key():
            return False, "Save a Gemini API key in Settings before testing."
        with self._lock:
            cfg = self._settings
        try:
            reply = self._call_with_failover(
                lambda entry: self._provider.health_ping(
                    api_key=entry.api_key,
                    model=cfg.model,
                    timeout_s=cfg.timeout_s,
                )
            )
        except AIProviderError as exc:
            msg = str(exc)
            if "not found" in msg.lower():
                try:
                    available = self.list_models()
                    if available:
                        sample = ", ".join(m.id for m in available[:4])
                        msg = f"{msg} Available: {sample}."
                except AIProviderError:
                    pass
            with self._lock:
                self._last_error = msg
            return False, msg
        with self._lock:
            self._last_error = None
        return True, f"Connected to {cfg.model} ({reply})."

    def try_resolve_text_confirmation(self, text: str) -> CommandResult | None:
        """Resolve pending confirmation(s) when the user replies confirm/cancel."""
        pending = self._permissions.list_pending()
        if not pending:
            return None
        normalized = _norm_reply(text)
        if normalized in _APPROVE_ALL_PHRASES:
            results = [self.resolve_confirmation(item.id, approved=True) for item in pending]
            return CommandResult(
                success=all(r.success for r in results),
                message=" ".join(r.message for r in results if r.message),
                intent="ai_agent",
            )
        if normalized in _REJECT_ALL_PHRASES:
            for item in pending:
                self.resolve_confirmation(item.id, approved=False)
            return CommandResult(
                success=False,
                message=f"Cancelled {len(pending)} pending action(s).",
                intent="ai_confirmation",
            )
        if normalized in _APPROVE_PHRASES:
            return self.resolve_confirmation(pending[-1].id, approved=True)
        if normalized in _REJECT_PHRASES:
            return self.resolve_confirmation(pending[-1].id, approved=False)
        return None

    def handle(self, prompt: str) -> CommandResult:
        """Plan and execute a natural-language request using Gemini and ToolRegistry."""
        with self._lock:
            cfg = self._settings

        if not cfg.enabled:
            return CommandResult(
                success=False,
                message=(
                    "Sorry, I can't do that locally yet. "
                    "Enable Gemini AI in Settings for natural-language planning."
                ),
                intent="ai_disabled",
            )

        if not self._key_store.has_api_key():
            return CommandResult(
                success=False,
                message="Gemini AI is enabled, but no API key is configured in Settings.",
                intent="ai_unconfigured",
            )

        system_instruction = self._context_builder.build_system_instruction()
        turns: list[Any] = [prompt.strip()]
        executed_steps: list[ExecutionStepResult] = []
        return self._run_turn_loop(
            cfg=cfg,
            original_prompt=prompt.strip(),
            system_instruction=system_instruction,
            turns=turns,
            executed_steps=executed_steps,
        )

    def resolve_confirmation(self, confirmation_id: str, *, approved: bool) -> CommandResult:
        """Approve or reject a paused AI plan and finish any remaining steps."""
        entry = self._permissions.pop_pending(confirmation_id)
        if entry is None:
            return CommandResult(
                success=False,
                message="That confirmation request has expired or was already handled.",
                intent="ai_confirmation",
            )

        if not approved:
            rejected_steps = list(entry.prior_results)
            for idx, action in enumerate(entry.queued_actions):
                rejected_steps.append(
                    ExecutionStepResult(
                        step_index=action.step_index,
                        tool_name=action.tool_name,
                        arguments=action.arguments,
                        status="rejected" if idx == 0 else "skipped",
                        success=False,
                        message="Cancelled by user." if idx == 0 else "Skipped after cancellation.",
                    )
                )
            self._events.publish(
                AI_CONFIRMATION_RESOLVED,
                {
                    "id": confirmation_id,
                    "approved": False,
                    "steps": [s.model_dump() for s in rejected_steps],
                },
            )
            return CommandResult(
                success=False,
                message="Cancelled the pending action.",
                intent="ai_confirmation",
                data={
                    "confirmation_id": confirmation_id,
                    "approved": False,
                    "ai_steps": [s.model_dump() for s in rejected_steps],
                },
            )

        with self._lock:
            cfg = self._settings

        results = list(entry.prior_results)
        batch_results: list[ExecutionStepResult] = []
        paused_again: CommandResult | None = None

        for idx, action in enumerate(entry.queued_actions):
            if idx == 0:
                tool_res = self._registry.invoke(
                    action.tool_name,
                    action.arguments,
                    confirmed=True,
                )
                step_res = ExecutionStepResult(
                    step_index=action.step_index,
                    tool_name=action.tool_name,
                    arguments=action.arguments,
                    status="confirmed" if tool_res.success else "failed",
                    success=tool_res.success,
                    message=tool_res.message,
                    data=tool_res.data,
                )
                results.append(step_res)
                batch_results.append(step_res)
                continue

            paused_again = self._execute_or_pause(
                action=action,
                remaining_actions=entry.queued_actions[idx:],
                original_prompt=entry.confirmation.original_prompt,
                all_results=results,
                batch_results=batch_results,
                turns=entry.conversation_turns,
            )
            if paused_again is not None:
                break

        self._events.publish(
            AI_CONFIRMATION_RESOLVED,
            {"id": confirmation_id, "approved": True, "steps": [s.model_dump() for s in results]},
        )

        if paused_again is not None:
            return paused_again

        turns = list(entry.conversation_turns)
        turns.append(
            ToolResultTurn(
                results=[
                    (r.tool_name, {"success": r.success, "message": r.message, "data": r.data})
                    for r in batch_results
                ]
            )
        )

        needs_followup = any(r.tool_name in _QUERY_TOOLS or not r.success for r in batch_results)
        if needs_followup and self._key_store.has_api_key() and cfg.enabled:
            system_instruction = self._context_builder.build_system_instruction()
            return self._run_turn_loop(
                cfg=cfg,
                original_prompt=entry.confirmation.original_prompt,
                system_instruction=system_instruction,
                turns=turns,
                executed_steps=results,
            )

        all_ok, summary = _summarize_steps(results)
        self._events.publish(
            AI_PLAN_COMPLETED,
            {"success": all_ok, "steps": [s.model_dump() for s in results]},
        )
        return CommandResult(
            success=all_ok,
            message=summary,
            intent="ai_agent",
            data={"ai_steps": [s.model_dump() for s in results]},
        )

    def _run_turn_loop(
        self,
        *,
        cfg: AISettings,
        original_prompt: str,
        system_instruction: str,
        turns: list[Any],
        executed_steps: list[ExecutionStepResult],
    ) -> CommandResult:
        tools = self._registry.tools()
        for _ in range(_MAX_MODEL_TURNS):
            try:
                turn = self._call_with_failover(
                    lambda entry: self._provider.generate_turn(
                        api_key=entry.api_key,
                        model=cfg.model,
                        system_instruction=system_instruction,
                        turns=turns,
                        tools=tools,
                        temperature=cfg.temperature,
                        timeout_s=cfg.timeout_s,
                    )
                )
            except AIProviderError as exc:
                with self._lock:
                    self._last_error = str(exc)
                if executed_steps:
                    all_ok, summary = _summarize_steps(executed_steps)
                    self._events.publish(
                        AI_PLAN_COMPLETED,
                        {"success": all_ok, "steps": [s.model_dump() for s in executed_steps]},
                    )
                    return CommandResult(
                        success=all_ok,
                        message=summary,
                        intent="ai_agent",
                        data={"ai_steps": [s.model_dump() for s in executed_steps]},
                    )
                return CommandResult(success=False, message=str(exc), intent="ai_error")

            with self._lock:
                self._last_error = None

            if not turn.function_calls:
                return self._finalize_turn(turn, executed_steps)

            if turn.raw_model_content is not None:
                turns.append(turn.raw_model_content)

            remaining_budget = max(0, cfg.max_plan_steps - len(executed_steps))
            if remaining_budget == 0:
                break

            planned_batch = [
                PlannedAction(
                    step_index=len(executed_steps) + idx,
                    tool_name=fc.name,
                    arguments=dict(fc.args),
                    rationale=f"Run {fc.name}",
                )
                for idx, fc in enumerate(turn.function_calls[:remaining_budget])
            ]

            batch_results: list[ExecutionStepResult] = []
            for idx, action in enumerate(planned_batch):
                paused = self._execute_or_pause(
                    action=action,
                    remaining_actions=planned_batch[idx:],
                    original_prompt=original_prompt,
                    all_results=executed_steps,
                    batch_results=batch_results,
                    turns=turns,
                )
                if paused is not None:
                    return paused

            if not any(r.tool_name in _QUERY_TOOLS or not r.success for r in batch_results):
                all_ok, summary = _summarize_steps(executed_steps)
                self._events.publish(
                    AI_PLAN_COMPLETED,
                    {"success": all_ok, "steps": [s.model_dump() for s in executed_steps]},
                )
                return CommandResult(
                    success=all_ok,
                    message=summary,
                    intent="ai_agent",
                    data={"ai_steps": [s.model_dump() for s in executed_steps]},
                )

            turns.append(
                ToolResultTurn(
                    results=[
                        (r.tool_name, {"success": r.success, "message": r.message, "data": r.data})
                        for r in batch_results
                    ]
                )
            )

        all_ok, summary = _summarize_steps(executed_steps)
        self._events.publish(
            AI_PLAN_COMPLETED,
            {"success": all_ok, "steps": [s.model_dump() for s in executed_steps]},
        )
        return CommandResult(
            success=all_ok,
            message=summary,
            intent="ai_agent",
            data={"ai_steps": [s.model_dump() for s in executed_steps]},
        )

    def _execute_or_pause(
        self,
        *,
        action: PlannedAction,
        remaining_actions: list[PlannedAction],
        original_prompt: str,
        all_results: list[ExecutionStepResult],
        batch_results: list[ExecutionStepResult],
        turns: list[Any],
    ) -> CommandResult | None:
        decision = self._permissions.evaluate(action.tool_name, action.arguments)
        if not decision.allowed:
            step_res = ExecutionStepResult(
                step_index=action.step_index,
                tool_name=action.tool_name,
                arguments=action.arguments,
                status="failed",
                success=False,
                message=decision.reason,
            )
            all_results.append(step_res)
            batch_results.append(step_res)
            return None

        validated_action = action.model_copy(
            update={
                "arguments": decision.validated_arguments,
                "requires_confirmation": decision.requires_confirmation,
            }
        )
        if decision.requires_confirmation:
            queued = [validated_action, *remaining_actions[1:]]
            summary = _format_action_summary(validated_action)
            confirmation = self._permissions.create_pending(
                original_prompt=original_prompt,
                summary=summary,
                queued_actions=queued,
                current_step_index=validated_action.step_index,
                prior_results=list(all_results),
                conversation_turns=list(turns),
            )
            self._events.publish(AI_CONFIRMATION_REQUIRED, confirmation.model_dump())
            return CommandResult(
                success=True,
                message=(
                    f"Confirmation required before running {summary}. "
                    "Say 'confirm' or click Approve to proceed, or 'cancel' to abort."
                ),
                intent="ai_confirmation",
                data={
                    "pending_confirmation": confirmation.model_dump(),
                    "ai_steps": [r.model_dump() for r in all_results],
                },
            )

        tool_res = self._registry.invoke(action.tool_name, decision.validated_arguments)
        step_res = ExecutionStepResult(
            step_index=action.step_index,
            tool_name=action.tool_name,
            arguments=decision.validated_arguments,
            status="executed" if tool_res.success else "failed",
            success=tool_res.success,
            message=tool_res.message,
            data=tool_res.data,
        )
        all_results.append(step_res)
        batch_results.append(step_res)
        return None

    def _finalize_turn(
        self,
        turn: ProviderTurn,
        executed_steps: list[ExecutionStepResult],
    ) -> CommandResult:
        if not executed_steps:
            reply = turn.text or "I couldn't determine an answer for that."
            return CommandResult(success=bool(turn.text), message=reply, intent="ai_answer")

        all_ok, deterministic_summary = _summarize_steps(executed_steps)
        if all_ok and turn.text:
            reply = turn.text
        elif not all_ok:
            # Always keep verified failure details visible even if model text was optimistic.
            reply = deterministic_summary
        else:
            reply = deterministic_summary

        self._events.publish(
            AI_PLAN_COMPLETED,
            {"success": all_ok, "steps": [s.model_dump() for s in executed_steps]},
        )
        return CommandResult(
            success=all_ok,
            message=reply,
            intent="ai_agent",
            data={"ai_steps": [s.model_dump() for s in executed_steps]},
        )
