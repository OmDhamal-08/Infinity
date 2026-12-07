"""Allowlisted tools for safe Windows folder and file operations."""

from __future__ import annotations

from pydantic import BaseModel, Field

from infinity.automation.automation_store import AutomationStore
from infinity.automation.file_controller import FileController
from infinity.core.tool_registry import Tool, ToolResult


class PathParams(BaseModel):
    path: str = Field(min_length=1)


class OpenFolderTool(Tool):
    name = "open_folder"
    description = "Open an existing folder by bookmark name, standard user alias, or path."
    params_model = PathParams

    def __init__(
        self,
        controller: FileController,
        store: AutomationStore | None = None,
    ) -> None:
        self._controller = controller
        self._store = store

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, PathParams)
        bookmarks = self._store.folder_bookmark_map() if self._store is not None else None
        res = self._controller.open_folder(params.path, bookmarks=bookmarks)
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())


class OpenFileTool(Tool):
    name = "open_file"
    description = "Open an existing file using its default Windows application."
    params_model = PathParams

    def __init__(self, controller: FileController) -> None:
        self._controller = controller

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, PathParams)
        res = self._controller.open_file(params.path)
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())


class CreateFolderTool(Tool):
    name = "create_folder"
    description = "Create a folder safely outside protected Windows system directories."
    params_model = PathParams

    def __init__(self, controller: FileController) -> None:
        self._controller = controller

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, PathParams)
        res = self._controller.create_folder(params.path)
        return ToolResult(success=res.success, message=res.message, data=res.model_dump())
