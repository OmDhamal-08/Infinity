"""Allowlisted tool registry with Pydantic parameter validation."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

logger = logging.getLogger("infinity.core.tool_registry")


@dataclass(frozen=True)
class ToolResult:
    """Normalized return value from any registered tool."""

    success: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)


class Tool(ABC):
    """Base contract for every executable action exposed to routers or AI planners."""

    name: str
    description: str
    params_model: type[BaseModel]
    requires_confirmation: bool = False

    @abstractmethod
    def execute(self, params: BaseModel) -> ToolResult:
        """Run the validated action and return a ToolResult."""


class ToolRegistry:
    """Allowlist of callable tools; validates inputs and isolates execution errors."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool by its unique name."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        """Return a registered tool or None."""
        return self._tools.get(name)

    def names(self) -> list[str]:
        """Return sorted registered tool names."""
        return sorted(self._tools)

    def tools(self) -> list[Tool]:
        """Return registered tools sorted by name."""
        return [self._tools[name] for name in sorted(self._tools)]

    def invoke(
        self,
        name: str,
        raw_params: dict[str, Any] | None = None,
        *,
        confirmed: bool = False,
    ) -> ToolResult:
        """Validate parameters, enforce confirmation, and execute a registered tool."""
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(success=False, message=f"Unknown tool '{name}'.")

        try:
            validated = tool.params_model.model_validate(raw_params or {})
        except ValidationError as exc:
            first = exc.errors()[0]["msg"] if exc.errors() else "invalid input"
            return ToolResult(
                success=False,
                message=f"Invalid parameters for '{name}': {first}",
            )

        if tool.requires_confirmation and not confirmed:
            return ToolResult(
                success=False,
                message=f"Action '{name}' requires confirmation before running.",
                data={"requires_confirmation": True},
            )

        try:
            return tool.execute(validated)
        except Exception:
            logger.exception("Tool '%s' raised an unexpected error.", name)
            return ToolResult(
                success=False,
                message=f"Something went wrong while running '{name}'.",
            )
