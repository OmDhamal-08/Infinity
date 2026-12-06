"""Unit tests for GetTimeTool and GetDateTool."""

from __future__ import annotations

from datetime import datetime

import pytest

from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.system_tools import GetDateTool, GetTimeTool

pytestmark = pytest.mark.unit


def test_get_time_and_date_tools() -> None:
    fixed = datetime(2026, 12, 6, 15, 5, 0)
    registry = ToolRegistry()
    registry.register(GetTimeTool(now=lambda: fixed))
    registry.register(GetDateTool(now=lambda: fixed))

    t = registry.invoke("get_time")
    assert t.success is True
    assert t.message == "It's 3:05 PM."

    d = registry.invoke("get_date")
    assert d.success is True
    assert d.message == "Today is Sunday, December 6."
    assert d.data["date"] == "2026-12-06"
