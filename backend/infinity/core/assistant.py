"""Transport-agnostic assistant orchestrator (shared by voice, REPL, and future API)."""

from __future__ import annotations

import logging
import re

from infinity.ai.orchestrator import AgentOrchestrator, is_confirmation_reply
from infinity.automation.browser_controller import BrowserKind
from infinity.automation.target_resolver import TargetKind, TargetResolver
from infinity.core.command_router import CommandRouter
from infinity.core.events import COMMAND_COMPLETED, COMMAND_RECEIVED, EventBus
from infinity.core.intents import CommandResult, Intent
from infinity.core.tool_registry import ToolRegistry

logger = logging.getLogger("infinity.core.assistant")

_HELP_MESSAGE = (
    "I can open applications, Chrome or Edge profiles by name, Gmail accounts, "
    "website bookmarks, folders, and saved workspace workflows, "
    "add, list, complete, or remove tasks, "
    "log offline activities, check activity summaries, pause or resume monitoring, "
    "tell you the current time or date, pause listening, or shut down."
)

_COMPOUND_CLAUSE_RE = re.compile(
    r"(?:\b(?:and|then|also)\b|,)\s+(?:please\s+)?(?:to\s+)?"
    r"(?:open|launch|start|run|switch|add|create|new|remind|complete|finish|mark|"
    r"delete|remove|list|show|check|view|log|pause|resume|tell|what|summarize)\b",
    re.IGNORECASE,
)
_RICH_TASK_METADATA_RE = re.compile(
    r"\b(?:priority|urgent|high|low|due|deadline|tomorrow|tonight|monday|tuesday|"
    r"wednesday|thursday|friday|saturday|sunday|estimated?)\b|"
    r"\bfor\s+\d+\s*(?:min|mins|minute|minutes|hr|hrs|hour|hours)\b",
    re.IGNORECASE,
)


def _should_delegate_to_agent(raw_text: str, intent: Intent) -> bool:
    """Detect compound multi-step or rich structured commands better handled by Gemini."""
    if intent.name in {"empty", "help", "pause_listening", "shutdown"}:
        return False
    if _COMPOUND_CLAUSE_RE.search(raw_text):
        return True
    return intent.name == "create_task" and bool(_RICH_TASK_METADATA_RE.search(raw_text))


class Assistant:
    """Routes text commands to registered tools and publishes lifecycle events."""

    def __init__(
        self,
        router: CommandRouter,
        registry: ToolRegistry,
        events: EventBus,
        *,
        resolver: TargetResolver | None = None,
        agent: AgentOrchestrator | None = None,
    ) -> None:
        self._router = router
        self._registry = registry
        self._events = events
        self._resolver = resolver
        self._agent = agent

    def is_pending_confirmation_reply(self, text: str) -> bool:
        """Return True when a confirmation is pending and text is a valid confirm/cancel reply."""
        return (
            self._agent is not None
            and bool(self._agent.permissions.list_pending())
            and is_confirmation_reply(text)
        )

    def handle_text(self, text: str) -> CommandResult:
        """Process a user text utterance and return a CommandResult."""
        # Privacy invariant: never log raw user transcripts at INFO or above.
        logger.debug("Handling user text: %r", text)
        self._events.publish(COMMAND_RECEIVED, {"has_text": bool(text.strip())})

        if self._agent is not None:
            confirm_result = self._agent.try_resolve_text_confirmation(text)
            if confirm_result is not None:
                self._events.publish(
                    COMMAND_COMPLETED,
                    {
                        "intent": confirm_result.intent,
                        "success": confirm_result.success,
                        "control": confirm_result.control,
                    },
                )
                return confirm_result

        intent = self._router.route(text)
        if (
            self._agent is not None
            and self._agent.is_ready()
            and _should_delegate_to_agent(text, intent)
        ):
            result = self._agent.handle(text)
        else:
            result = self._dispatch(intent.name, intent.slots, raw_text=text)

        self._events.publish(
            COMMAND_COMPLETED,
            {"intent": result.intent, "success": result.success, "control": result.control},
        )
        return result

    def _dispatch(
        self,
        intent_name: str,
        slots: dict[str, str],
        *,
        raw_text: str = "",
    ) -> CommandResult:
        if intent_name == "empty":
            return CommandResult(
                success=False,
                message="I didn't hear a command.",
                intent="empty",
            )

        if intent_name == "help":
            return CommandResult(success=True, message=_HELP_MESSAGE, intent="help")

        if intent_name == "pause_listening":
            return CommandResult(
                success=True,
                message="Pausing listening.",
                intent="pause_listening",
                control="pause",
            )

        if intent_name == "shutdown":
            return CommandResult(
                success=True,
                message="Goodbye.",
                intent="shutdown",
                control="shutdown",
            )

        if intent_name == "get_time":
            tool_res = self._registry.invoke("get_time")
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="get_time",
                data=tool_res.data,
            )

        if intent_name == "get_date":
            tool_res = self._registry.invoke("get_date")
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="get_date",
                data=tool_res.data,
            )

        if intent_name == "open_app":
            query = slots.get("app", "")
            if self._resolver is not None:
                return self._dispatch_resolved(query, raw_text=raw_text)
            tool_res = self._registry.invoke("open_application", {"app_name": query})
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_app",
                data=tool_res.data,
            )

        if intent_name == "open_profile":
            query = slots.get("query", "")
            raw_browser = slots.get("browser", "")
            browser_hint: BrowserKind | None = (
                raw_browser if raw_browser in ("chrome", "edge") else None  # type: ignore[assignment]
            )
            if self._resolver is not None:
                return self._dispatch_resolved(
                    query,
                    hint="browser_profile",
                    browser_hint=browser_hint,
                    raw_text=raw_text,
                )
            tool_res = self._registry.invoke(
                "open_browser_profile",
                {"browser": browser_hint or "chrome", "profile_directory": query},
            )
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_profile",
                data=tool_res.data,
            )

        if intent_name == "open_website":
            query = slots.get("query", "")
            if self._resolver is not None:
                return self._dispatch_resolved(query, hint="website", raw_text=raw_text)
            tool_res = self._registry.invoke("open_url", {"url": query})
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_website",
                data=tool_res.data,
            )

        if intent_name == "run_workflow":
            tool_res = self._registry.invoke(
                "run_workflow",
                {"workflow": slots.get("workflow", "")},
            )
            if not tool_res.success and self._agent is not None and self._agent.is_ready():
                return self._agent.handle(raw_text)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="run_workflow",
                data=tool_res.data,
            )

        if intent_name == "open_gmail":
            params: dict[str, object] = {}
            if "account_index" in slots:
                params["account_index"] = int(slots["account_index"])
            elif "shortcut" in slots:
                params["shortcut_name"] = slots["shortcut"]
            tool_res = self._registry.invoke("open_gmail_account", params)
            if not tool_res.success and self._agent is not None and self._agent.is_ready():
                return self._agent.handle(raw_text)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_gmail",
                data=tool_res.data,
            )

        if intent_name == "open_folder":
            tool_res = self._registry.invoke("open_folder", {"path": slots.get("path", "")})
            if (
                not tool_res.success
                and self._agent is not None
                and self._agent.is_ready()
                and any(sep in raw_text.lower() for sep in (" and ", " then "))
            ):
                return self._agent.handle(raw_text)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_folder",
                data=tool_res.data,
            )

        if intent_name == "create_task":
            tool_params: dict[str, object] = {"title": slots.get("title", "")}
            if slots.get("recurrence") == "daily":
                tool_params["recurrence"] = "daily"
            tool_res = self._registry.invoke("create_task", tool_params)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="create_task",
                data=tool_res.data,
            )

        if intent_name == "list_tasks":
            pending_only = slots.get("pending_only") == "true"
            tool_res = self._registry.invoke("list_tasks", {"pending_only": pending_only})
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="list_tasks",
                data=tool_res.data,
            )

        if intent_name == "complete_task":
            tool_res = self._registry.invoke("complete_task", {"task": slots.get("task", "")})
            if not tool_res.success and self._agent is not None and self._agent.is_ready():
                return self._agent.handle(raw_text)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="complete_task",
                data=tool_res.data,
            )

        if intent_name == "delete_task":
            tool_res = self._registry.invoke("delete_task", {"task": slots.get("task", "")})
            if not tool_res.success and self._agent is not None and self._agent.is_ready():
                return self._agent.handle(raw_text)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="delete_task",
                data=tool_res.data,
            )

        if intent_name == "pause_monitoring":
            mon_params: dict[str, object] = {}
            if "minutes" in slots:
                mon_params["minutes"] = int(slots["minutes"])
            tool_res = self._registry.invoke("pause_monitoring", mon_params)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="pause_monitoring",
                data=tool_res.data,
            )

        if intent_name == "resume_monitoring":
            tool_res = self._registry.invoke("resume_monitoring")
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="resume_monitoring",
                data=tool_res.data,
            )

        if intent_name == "activity_summary":
            tool_res = self._registry.invoke("get_activity_summary")
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="activity_summary",
                data=tool_res.data,
            )

        if intent_name == "log_manual_activity":
            act_params: dict[str, object] = {
                "title": slots.get("title", ""),
                "duration_minutes": int(slots.get("minutes", "0")),
            }
            if "category" in slots:
                act_params["category"] = slots["category"]
            tool_res = self._registry.invoke("log_manual_activity", act_params)
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="log_manual_activity",
                data=tool_res.data,
            )

        if intent_name == "unknown" and self._agent is not None and self._agent.is_ready():
            return self._agent.handle(raw_text)

        return CommandResult(
            success=False,
            message="Sorry, I can't do that yet.",
            intent="unknown",
        )

    def _dispatch_resolved(
        self,
        query: str,
        *,
        hint: TargetKind | None = None,
        browser_hint: BrowserKind | None = None,
        raw_text: str = "",
    ) -> CommandResult:
        assert self._resolver is not None
        outcome = self._resolver.resolve(query, hint=hint, browser_hint=browser_hint)
        if outcome.status != "matched" or outcome.target is None:
            if (
                outcome.status == "not_found"
                and self._agent is not None
                and self._agent.is_ready()
                and raw_text.strip()
            ):
                return self._agent.handle(raw_text)
            fallback_intent = (
                "open_profile"
                if hint == "browser_profile"
                else "open_website"
                if hint == "website"
                else "open_app"
            )
            return CommandResult(
                success=False,
                message=outcome.message,
                intent=fallback_intent,
                data={"candidates": [c.model_dump() for c in outcome.candidates]},
            )
        target = outcome.target
        tool_res = self._registry.invoke(target.tool_name, target.tool_params)
        return CommandResult(
            success=tool_res.success,
            message=tool_res.message,
            intent=target.intent,
            data={**tool_res.data, "resolved_kind": target.kind, "resolved_name": target.name},
        )
