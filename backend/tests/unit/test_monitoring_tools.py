"""Unit tests for Phase 6 monitoring tools and offline CommandRouter intents."""

from __future__ import annotations

import pytest

from infinity.config.settings import load_settings
from infinity.core.bootstrap import build_core_components

pytestmark = pytest.mark.unit


def test_offline_command_router_and_monitoring_tools() -> None:
    settings = load_settings(monitoring={"consent_granted": True, "enabled": True})
    components = build_core_components(settings)

    try:
        logged = components.assistant.handle_text(
            "log 25 minutes of reading clean architecture as learning"
        )
        assert logged.success is True
        assert logged.intent == "log_manual_activity"
        assert "25 minute(s)" in logged.message

        summary = components.assistant.handle_text("show my activity summary")
        assert summary.success is True
        assert summary.intent == "activity_summary"
        assert "25 min learning" in summary.message

        paused = components.assistant.handle_text("pause monitoring for 15 minutes")
        assert paused.success is True
        assert paused.intent == "pause_monitoring"
        assert components.activity_service.status().paused is True

        resumed = components.assistant.handle_text("resume monitoring")
        assert resumed.success is True
        assert resumed.intent == "resume_monitoring"
        assert components.activity_service.status().paused is False
    finally:
        components.db.dispose()
