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
COMMAND_RECEIVED = "command.received"
COMMAND_COMPLETED = "command.completed"


class EventBus:
    """Thread-safe publish/subscribe bus that isolates handler failures."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event: str, handler: EventHandler) -> None:
        """Register a handler for a named event."""
        with self._lock:
            self._subscribers[event].append(handler)

    def publish(self, event: str, payload: dict[str, Any] | None = None) -> None:
        """Deliver an event payload to all current subscribers without raising."""
        data = dict(payload) if payload is not None else {}
        with self._lock:
            handlers = list(self._subscribers.get(event, ()))

        for handler in handlers:
            try:
                handler(event, data)
            except Exception:
                logger.exception("Event handler failed for event '%s'.", event)
