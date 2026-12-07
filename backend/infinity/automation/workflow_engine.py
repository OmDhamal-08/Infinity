"""Declarative multi-step workflows with ToolRegistry execution and per-step verification."""

from __future__ import annotations

import difflib
import os
import re
import tempfile
import threading
import time
import tomllib
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import tomli_w
from pydantic import BaseModel, Field

from infinity.automation.browser_controller import BrowserKind
from infinity.core.events import (
    WORKFLOW_COMPLETED,
    WORKFLOW_STARTED,
    WORKFLOW_STEP_COMPLETED,
    EventBus,
)
from infinity.core.tool_registry import ToolRegistry


class OpenAppStep(BaseModel):
    type: Literal["open_app"] = "open_app"
    app_name: str = Field(min_length=1)
    label: str | None = None


class OpenBrowserProfileStep(BaseModel):
    type: Literal["open_browser_profile"] = "open_browser_profile"
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    urls: list[str] = Field(default_factory=list)
    label: str | None = None


class OpenGmailStep(BaseModel):
    type: Literal["open_gmail"] = "open_gmail"
    account_index: int = Field(default=0, ge=0, le=20)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    label: str | None = None


class OpenFolderStep(BaseModel):
    type: Literal["open_folder"] = "open_folder"
    path: str = Field(min_length=1)
    label: str | None = None


class OpenFileStep(BaseModel):
    type: Literal["open_file"] = "open_file"
    path: str = Field(min_length=1)
    label: str | None = None


class WaitStep(BaseModel):
    type: Literal["wait"] = "wait"
    seconds: float = Field(default=1.0, ge=0.1, le=15.0)
    label: str | None = None


WorkflowStep = Annotated[
    OpenAppStep | OpenBrowserProfileStep | OpenGmailStep | OpenFolderStep | OpenFileStep | WaitStep,
    Field(discriminator="type"),
]


class WorkflowDefinition(BaseModel):
    """Declarative multi-step automation workflow."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    stop_on_error: bool = True
    steps: list[WorkflowStep] = Field(min_length=1, max_length=30)


class WorkflowStepResult(BaseModel):
    """Per-step execution and verification record."""

    index: int
    type: str
    label: str
    status: Literal["passed", "failed", "skipped"]
    verified: bool
    message: str
    duration_ms: int


class WorkflowRunResult(BaseModel):
    """Aggregated outcome of running a workflow."""

    run_id: str
    workflow_id: str
    workflow_name: str
    success: bool
    message: str
    started_at: str
    finished_at: str
    total_steps: int
    passed_steps: int
    failed_steps: int
    skipped_steps: int
    steps: list[WorkflowStepResult]


class _WorkflowFileModel(BaseModel):
    workflows: list[WorkflowDefinition] = Field(default_factory=list)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "workflow"


def _normalize(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _strip_none_recursive(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _strip_none_recursive(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_none_recursive(item) for item in value]
    return value


def _atomic_write_toml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = tomli_w.dumps(_strip_none_recursive(data))
    fd, tmp_name = tempfile.mkstemp(
        prefix=".workflows-",
        suffix=".toml.tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(rendered)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _step_label(step: WorkflowStep) -> str:
    if step.label and step.label.strip():
        return step.label.strip()
    if isinstance(step, OpenAppStep):
        return f"Open {step.app_name}"
    if isinstance(step, OpenBrowserProfileStep):
        profile = f" ({step.profile_directory})" if step.profile_directory else ""
        return f"Open {step.browser.title()}{profile}"
    if isinstance(step, OpenGmailStep):
        return f"Open Gmail account {step.account_index}"
    if isinstance(step, OpenFolderStep):
        return f"Open folder {step.path}"
    if isinstance(step, OpenFileStep):
        return f"Open file {step.path}"
    return f"Wait {step.seconds:.1f}s"


class WorkflowStore:
    """Thread-safe CRUD store for %APPDATA%\\Infinity\\workflows.toml."""

    def __init__(self, file_path: Path) -> None:
        self._file_path = file_path
        self._lock = threading.RLock()
        self._workflows: dict[str, WorkflowDefinition] = {}
        self.reload()

    def reload(self) -> None:
        with self._lock:
            if not self._file_path.exists():
                self._workflows = {}
                return
            raw = tomllib.loads(self._file_path.read_text(encoding="utf-8"))
            parsed = _WorkflowFileModel.model_validate(raw)
            self._workflows = {wf.id: wf for wf in parsed.workflows}

    def _save_locked(self) -> None:
        rows = [
            wf.model_dump() for wf in sorted(self._workflows.values(), key=lambda w: w.name.lower())
        ]
        _atomic_write_toml(self._file_path, {"workflows": rows})

    def list_workflows(self) -> list[WorkflowDefinition]:
        with self._lock:
            return sorted(self._workflows.values(), key=lambda w: w.name.lower())

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition | None:
        with self._lock:
            return self._workflows.get(workflow_id)

    def resolve_workflow(self, query: str) -> WorkflowDefinition | None:
        key = _normalize(query)
        if not key:
            return None
        with self._lock:
            lookup: dict[str, WorkflowDefinition] = {}
            for wf in self._workflows.values():
                for candidate in (wf.id, wf.name, *wf.aliases):
                    norm = _normalize(candidate)
                    if norm:
                        lookup[norm] = wf
        if key in lookup:
            return lookup[key]
        matches = difflib.get_close_matches(key, list(lookup.keys()), n=1, cutoff=0.72)
        return lookup[matches[0]] if matches else None

    def upsert_workflow(self, workflow: WorkflowDefinition) -> WorkflowDefinition:
        wid = workflow.id.strip() or _slugify(workflow.name)
        clean = workflow.model_copy(
            update={
                "id": wid,
                "name": workflow.name.strip(),
                "aliases": [a.strip() for a in workflow.aliases if a.strip()],
                "description": workflow.description.strip(),
            }
        )
        with self._lock:
            self._workflows[wid] = clean
            self._save_locked()
            return clean

    def delete_workflow(self, workflow_id: str) -> bool:
        with self._lock:
            if workflow_id not in self._workflows:
                return False
            del self._workflows[workflow_id]
            self._save_locked()
            return True

    def create_placement_template(
        self,
        *,
        profile_directory: str | None = "Default",
        gmail_account_index: int = 0,
        workspace_folder: str = "Documents",
    ) -> WorkflowDefinition:
        """Create or update a starter Placement Prep Workspace workflow."""
        template = WorkflowDefinition(
            id="placement-workspace",
            name="Placement Workspace",
            aliases=["placement", "placement prep", "interview prep"],
            description=(
                "Opens VS Code, Chrome with coding & job portals, your placement Gmail account, "
                "and your workspace folder."
            ),
            stop_on_error=False,
            steps=[
                OpenAppStep(app_name="VS Code", label="Launch VS Code"),
                OpenBrowserProfileStep(
                    browser="chrome",
                    profile_directory=profile_directory,
                    urls=["https://leetcode.com/problemset/", "https://www.linkedin.com/jobs/"],
                    label="Open Chrome coding & job portals",
                ),
                OpenGmailStep(
                    account_index=gmail_account_index,
                    browser="chrome",
                    profile_directory=profile_directory,
                    label="Open Placement Gmail",
                ),
                OpenFolderStep(
                    path=workspace_folder,
                    label=f"Open {workspace_folder} folder",
                ),
            ],
        )
        return self.upsert_workflow(template)

    def names(self) -> list[str]:
        with self._lock:
            return sorted(wf.name for wf in self._workflows.values())


class WorkflowEngine:
    """Executes declarative workflows strictly through ToolRegistry with per-step verification."""

    def __init__(
        self,
        tool_registry: ToolRegistry,
        events: EventBus,
        *,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._tools = tool_registry
        self._events = events
        self._sleep = sleep_fn

    def run(self, workflow: WorkflowDefinition) -> WorkflowRunResult:
        """Execute all steps sequentially, verifying each step and publishing live events."""
        run_id = uuid.uuid4().hex[:12]
        started_at = datetime.now(UTC).isoformat()

        self._events.publish(
            WORKFLOW_STARTED,
            {
                "run_id": run_id,
                "workflow_id": workflow.id,
                "workflow_name": workflow.name,
                "total_steps": len(workflow.steps),
            },
        )

        results: list[WorkflowStepResult] = []
        halted = False

        for index, step in enumerate(workflow.steps):
            label = _step_label(step)
            if halted:
                skipped = WorkflowStepResult(
                    index=index,
                    type=step.type,
                    label=label,
                    status="skipped",
                    verified=False,
                    message="Skipped after previous step failed.",
                    duration_ms=0,
                )
                results.append(skipped)
                self._events.publish(
                    WORKFLOW_STEP_COMPLETED,
                    {
                        "run_id": run_id,
                        "workflow_id": workflow.id,
                        "step": skipped.model_dump(),
                    },
                )
                continue

            step_start = time.monotonic()
            ok, msg = self._execute_step(step)
            duration_ms = round((time.monotonic() - step_start) * 1000)

            step_res = WorkflowStepResult(
                index=index,
                type=step.type,
                label=label,
                status="passed" if ok else "failed",
                verified=ok,
                message=msg,
                duration_ms=duration_ms,
            )
            results.append(step_res)
            self._events.publish(
                WORKFLOW_STEP_COMPLETED,
                {
                    "run_id": run_id,
                    "workflow_id": workflow.id,
                    "step": step_res.model_dump(),
                },
            )
            if not ok and workflow.stop_on_error:
                halted = True

        passed = sum(1 for r in results if r.status == "passed")
        failed = sum(1 for r in results if r.status == "failed")
        skipped_count = sum(1 for r in results if r.status == "skipped")
        success = failed == 0

        if success:
            summary = f"Completed {workflow.name} ({passed}/{len(results)} steps verified)."
        else:
            summary = (
                f"{workflow.name} finished with {failed} failed step(s) "
                f"({passed}/{len(results)} verified)."
            )

        run_result = WorkflowRunResult(
            run_id=run_id,
            workflow_id=workflow.id,
            workflow_name=workflow.name,
            success=success,
            message=summary,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            total_steps=len(results),
            passed_steps=passed,
            failed_steps=failed,
            skipped_steps=skipped_count,
            steps=results,
        )

        self._events.publish(WORKFLOW_COMPLETED, run_result.model_dump())
        return run_result

    def _execute_step(self, step: WorkflowStep) -> tuple[bool, str]:
        if isinstance(step, WaitStep):
            self._sleep(step.seconds)
            return True, f"Waited {step.seconds:.1f}s."

        if isinstance(step, OpenAppStep):
            res = self._tools.invoke("open_application", {"app_name": step.app_name})
            return res.success, res.message

        if isinstance(step, OpenBrowserProfileStep):
            res = self._tools.invoke(
                "open_browser_profile",
                {
                    "browser": step.browser,
                    "profile_directory": step.profile_directory,
                    "urls": step.urls,
                },
            )
            return res.success, res.message

        if isinstance(step, OpenGmailStep):
            res = self._tools.invoke(
                "open_gmail_account",
                {
                    "account_index": step.account_index,
                    "browser": step.browser,
                    "profile_directory": step.profile_directory,
                },
            )
            return res.success, res.message

        if isinstance(step, OpenFolderStep):
            res = self._tools.invoke("open_folder", {"path": step.path})
            return res.success, res.message

        res = self._tools.invoke("open_file", {"path": step.path})
        return res.success, res.message
