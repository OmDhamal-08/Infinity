"""Tool exposing safe Windows application launching through ToolRegistry."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from infinity.automation.app_controller import AppController
from infinity.automation.app_registry import AppEntry
from infinity.core.tool_registry import Tool, ToolResult


class AppResolver(Protocol):
    def resolve(self, spoken: str) -> AppEntry | None: ...


class OpenApplicationParams(BaseModel):
    """Parameters for opening a registered Windows application."""

    app_name: str = Field(min_length=1)


class OpenApplicationTool(Tool):
    """Resolve an application name against AppRegistry/AppStore and launch via AppController."""

    name = "open_application"
    description = "Open a registered Windows application by name or alias."
    params_model = OpenApplicationParams

    def __init__(self, registry: AppResolver, controller: AppController) -> None:
        self._registry = registry
        self._controller = controller

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, OpenApplicationParams)
        entry = self._registry.resolve(params.app_name)
        if entry is None:
            return ToolResult(
                success=False,
                message=f"I couldn't find an app called {params.app_name}.",
            )

        launch_res = self._controller.launch(entry)
        return ToolResult(
            success=launch_res.success,
            message=launch_res.message,
            data={"app": entry.name, "pid": launch_res.pid},
        )
