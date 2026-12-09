"""Minimal, privacy-bounded runtime context builder for Gemini system instructions."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from infinity.automation.app_store import AppStore
from infinity.automation.automation_store import AutomationStore
from infinity.automation.browser_controller import BrowserProfile, discover_browser_profiles
from infinity.automation.workflow_engine import WorkflowStore
from infinity.productivity.task_service import TaskService

_MAX_CONTEXT_ITEMS = 20


class ContextBuilder:
    """Assembles safe local catalog names and active task summaries without raw logs."""

    def __init__(
        self,
        *,
        app_store: AppStore,
        automation_store: AutomationStore,
        workflow_store: WorkflowStore,
        task_service: TaskService,
        profile_discoverer: Callable[[], list[BrowserProfile]] = discover_browser_profiles,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._app_store = app_store
        self._automation_store = automation_store
        self._workflow_store = workflow_store
        self._task_service = task_service
        self._profile_discoverer = profile_discoverer
        self._now = now

    def build_system_instruction(self) -> str:
        """Return grounded system instructions containing only minimal local metadata."""
        current = self._now()
        apps = ", ".join(self._app_store.names()[:40]) or "none"
        workflows = (
            ", ".join(wf.name for wf in self._workflow_store.list_workflows()[:20]) or "none"
        )
        websites = (
            ", ".join(bm.name for bm in self._automation_store.list_website_bookmarks()[:20])
            or "none"
        )
        folders = (
            ", ".join(bm.name for bm in self._automation_store.list_folder_bookmarks()[:20])
            or "none"
        )
        gmail_shortcuts = (
            ", ".join(sc.name for sc in self._automation_store.list_gmail_shortcuts()[:20])
            or "none"
        )
        try:
            profiles = (
                ", ".join(
                    f"{p.display_name} ({p.browser}:{p.directory})"
                    for p in self._profile_discoverer()[:12]
                )
                or "none"
            )
        except Exception:
            profiles = "none"

        active_tasks = [t for t in self._task_service.list_tasks() if t.status != "done"][
            :_MAX_CONTEXT_ITEMS
        ]
        if active_tasks:
            task_lines = []
            for task in active_tasks:
                due = f", due {task.due_at.date().isoformat()}" if task.due_at else ""
                rec = ", daily" if task.recurrence == "daily" else ""
                task_lines.append(
                    f"- [{task.id}] {task.title} ({task.status}, {task.priority}{rec}{due})"
                )
            tasks_block = "\n".join(task_lines)
        else:
            tasks_block = "- none"

        return (
            "You are Infinity, a local-first Windows desktop assistant.\n"
            f"Current local date and time: {current.strftime('%A, %Y-%m-%d %H:%M')}.\n\n"
            "Rules:\n"
            "- Only call the provided allowlisted tools. Never invent tools or shell commands.\n"
            "- Use exact registered names from the lists below for launch/workflow/task tools.\n"
            "- Keep final replies concise, practical, and natural for speech or a desktop UI.\n"
            "- Report only verified tool outcomes; never claim success when success=false.\n\n"
            f"Registered apps: {apps}\n"
            f"Saved workflows: {workflows}\n"
            f"Website bookmarks: {websites}\n"
            f"Folder bookmarks: {folders}\n"
            f"Gmail shortcuts: {gmail_shortcuts}\n"
            f"Browser profiles: {profiles}\n"
            f"Pending tasks:\n{tasks_block}"
        )
