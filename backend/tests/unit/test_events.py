"""Unit tests for the thread-safe EventBus."""

from __future__ import annotations

from typing import Any

import pytest

from infinity.core.events import EventBus

pytestmark = pytest.mark.unit


def test_event_bus_delivers_payload_to_subscribers() -> None:
    bus = EventBus()
    received: list[tuple[str, dict[str, Any]]] = []
    bus.subscribe("voice.state_changed", lambda evt, data: received.append((evt, data)))

    bus.publish("voice.state_changed", {"state": "idle"})
    assert received == [("voice.state_changed", {"state": "idle"})]


def test_event_bus_isolates_handler_exceptions() -> None:
    bus = EventBus()
    seen: list[str] = []

    def bad_handler(evt: str, data: dict[str, Any]) -> None:
        del evt, data
        raise RuntimeError("boom")

    bus.subscribe("evt", bad_handler)
    bus.subscribe("evt", lambda evt, data: seen.append(evt))

    bus.publish("evt", {"k": "v"})
    assert seen == ["evt"]
