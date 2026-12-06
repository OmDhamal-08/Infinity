"""Unit tests for ToolRegistry validation, confirmation, and error isolation."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, Field

from infinity.core.tool_registry import Tool, ToolRegistry, ToolResult

pytestmark = pytest.mark.unit


class _EchoParams(BaseModel):
    text: str = Field(min_length=1)


class _EchoTool(Tool):
    name = "echo"
    description = "Echo text."
    params_model = _EchoParams

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, _EchoParams)
        return ToolResult(success=True, message=params.text)


class _ConfirmTool(Tool):
    name = "danger"
    description = "Needs confirmation."
    params_model = _EchoParams
    requires_confirmation = True

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, _EchoParams)
        return ToolResult(success=True, message=f"ran {params.text}")


class _BoomTool(Tool):
    name = "boom"
    description = "Always raises."
    params_model = _EchoParams

    def execute(self, params: BaseModel) -> ToolResult:
        del params
        raise RuntimeError("kaboom")


def test_register_get_names_and_duplicate() -> None:
    registry = ToolRegistry()
    tool = _EchoTool()
    registry.register(tool)

    assert registry.get("echo") is tool
    assert registry.get("missing") is None
    assert registry.names() == ["echo"]

    with pytest.raises(ValueError, match="already registered"):
        registry.register(_EchoTool())


def test_invoke_success_and_error_paths() -> None:
    registry = ToolRegistry()
    registry.register(_EchoTool())
    registry.register(_ConfirmTool())
    registry.register(_BoomTool())

    ok = registry.invoke("echo", {"text": "hello"})
    assert ok.success is True
    assert ok.message == "hello"

    unknown = registry.invoke("nope")
    assert unknown.success is False
    assert "Unknown tool" in unknown.message

    bad_params = registry.invoke("echo", {"text": ""})
    assert bad_params.success is False
    assert "Invalid parameters" in bad_params.message

    unconfirmed = registry.invoke("danger", {"text": "x"})
    assert unconfirmed.success is False
    assert unconfirmed.data.get("requires_confirmation") is True

    confirmed = registry.invoke("danger", {"text": "x"}, confirmed=True)
    assert confirmed.success is True
    assert confirmed.message == "ran x"

    crashed = registry.invoke("boom", {"text": "x"})
    assert crashed.success is False
    assert "went wrong" in crashed.message
