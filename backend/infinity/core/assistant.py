"""Transport-agnostic assistant orchestrator (shared by voice, REPL, and future API)."""

from __future__ import annotations

import logging

from infinity.core.command_router import CommandRouter
from infinity.core.events import COMMAND_COMPLETED, COMMAND_RECEIVED, EventBus
from infinity.core.intents import CommandResult
from infinity.core.tool_registry import ToolRegistry

logger = logging.getLogger("infinity.core.assistant")

_HELP_MESSAGE = (
    "I can open applications like Notepad, Calculator, VS Code, Chrome, or Settings, "
    "tell you the current time or date, pause listening, or shut down."
)


class Assistant:
    """Routes text commands to registered tools and publishes lifecycle events."""

    def __init__(
        self,
        router: CommandRouter,
        registry: ToolRegistry,
        events: EventBus,
    ) -> None:
        self._router = router
        self._registry = registry
        self._events = events

    def handle_text(self, text: str) -> CommandResult:
        """Process a user text utterance and return a CommandResult."""
        # Privacy invariant: never log raw user transcripts at INFO or above.
        logger.debug("Handling user text: %r", text)
        self._events.publish(COMMAND_RECEIVED, {"has_text": bool(text.strip())})

        intent = self._router.route(text)
        result = self._dispatch(intent.name, intent.slots)

        self._events.publish(
            COMMAND_COMPLETED,
            {"intent": result.intent, "success": result.success, "control": result.control},
        )
        return result

    def _dispatch(self, intent_name: str, slots: dict[str, str]) -> CommandResult:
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
            tool_res = self._registry.invoke("open_application", {"app_name": slots.get("app", "")})
            return CommandResult(
                success=tool_res.success,
                message=tool_res.message,
                intent="open_app",
                data=tool_res.data,
            )

        return CommandResult(
            success=False,
            message="Sorry, I can't do that yet.",
            intent="unknown",
        )
