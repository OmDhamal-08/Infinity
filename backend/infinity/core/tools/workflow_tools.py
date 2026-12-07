"""Allowlisted tool for executing saved declarative multi-step workflows."""

from __future__ import annotations

from pydantic import BaseModel, Field

from infinity.automation.workflow_engine import WorkflowEngine, WorkflowStore
from infinity.core.tool_registry import Tool, ToolResult


class RunWorkflowParams(BaseModel):
    workflow: str = Field(min_length=1)


class RunWorkflowTool(Tool):
    name = "run_workflow"
    description = "Run a saved multi-step workspace workflow by name, alias, or ID."
    params_model = RunWorkflowParams

    def __init__(self, store: WorkflowStore, engine: WorkflowEngine) -> None:
        self._store = store
        self._engine = engine

    def execute(self, params: BaseModel) -> ToolResult:
        assert isinstance(params, RunWorkflowParams)
        workflow = self._store.resolve_workflow(params.workflow)
        if workflow is None:
            return ToolResult(
                success=False,
                message=f"I couldn't find a saved workflow called '{params.workflow}'.",
            )
        run_result = self._engine.run(workflow)
        return ToolResult(
            success=run_result.success,
            message=run_result.message,
            data=run_result.model_dump(),
        )
