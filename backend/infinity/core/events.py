"""Lightweight thread-safe in-process pub/sub event bus."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger("infinity.core.events")

EventHandler = Callable[[str, dict[str, Any]], None]

VOICE_STATE_CHANGED = "voice.state_changed"
VOICE_WAKE_DETECTED = "voice.wake_detected"
VOICE_TRANSCRIPTION = "voice.transcription"
VOICE_RESPONSE = "voice.response"
COMMAND_RECEIVED = "command.received"
COMMAND_COMPLETED = "command.completed"
SETTINGS_UPDATED = "settings.updated"
SYSTEM_STATUS = "system.status"
WORKFLOW_STARTED = "workflow.started"
WORKFLOW_STEP_COMPLETED = "workflow.step_completed"
WORKFLOW_COMPLETED = "workflow.completed"
TASKS_UPDATED = "tasks.updated"
SYNC_STATUS_CHANGED = "sync.status_changed"
AI_CONFIRMATION_REQUIRED = "ai.confirmation_required"
AI_CONFIRMATION_RESOLVED = "ai.confirmation_resolved"
AI_PLAN_COMPLETED = "ai.plan_completed"
MONITORING_STATUS_CHANGED = "monitoring.status_changed"
MONITORING_ACTIVITY_UPDATED = "monitoring.activity_updated"


class EventBus:
    """Thread-safe publish/subscribe bus that isolates handler failures."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._wildcard_subscribers: list[EventHandler] = []

    def subscribe(self, event: str, handler: EventHandler) -> Callable[[], None]:
        """Register a handler for a named event and return an unsubscribe callback."""
        with self._lock:
            self._subscribers[event].append(handler)
        return lambda: self.unsubscribe(event, handler)

    def unsubscribe(self, event: str, handler: EventHandler) -> None:
        """Remove a previously registered handler for a named event."""
        with self._lock:
            handlers = self._subscribers.get(event)
            if handlers is not None and handler in handlers:
                handlers.remove(handler)

    def subscribe_all(self, handler: EventHandler) -> Callable[[], None]:
        """Register a handler notified for every published event."""
        with self._lock:
            self._wildcard_subscribers.append(handler)

        def _unsubscribe() -> None:
            with self._lock:
                if handler in self._wildcard_subscribers:
                    self._wildcard_subscribers.remove(handler)

        return _unsubscribe

    def publish(self, event: str, payload: dict[str, Any] | None = None) -> None:
        """Deliver an event payload to all current subscribers without raising."""
        data = dict(payload) if payload is not None else {}
        with self._lock:
            handlers = list(self._subscribers.get(event, ())) + list(self._wildcard_subscribers)

        for handler in handlers:
            try:
                handler(event, data)
            except Exception:
                logger.exception("Event handler failed for event '%s'.", event)
