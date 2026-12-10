"""Local data export and confirmed purge controls for user privacy."""

from __future__ import annotations

import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from infinity import __version__
from infinity.config.paths import resolve_config_file
from infinity.config.settings import Settings
from infinity.database.task_repository import TaskRecord, TaskRepository
from infinity.monitoring.repository import ActivityRepository


class LocalDataExport(BaseModel):
    """Portable JSON export of Infinity local tasks and non-secret user configuration."""

    schema_version: int = 1
    app_version: str = __version__
    exported_at: str
    tasks: list[TaskRecord]
    config: dict[str, Any]
    apps: dict[str, Any]
    automation: dict[str, Any]
    workflows: dict[str, Any]


def _read_optional_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def export_local_data(settings: Settings, task_repo: TaskRepository) -> LocalDataExport:
    """Build a portable export bundle without including any credential secrets."""
    tasks = task_repo.list_tasks(include_deleted=False)
    config_data = _read_optional_toml(resolve_config_file())
    # Keep export clean of any legacy credential fields if a user edited TOML manually.
    if isinstance(config_data.get("sync"), dict):
        config_data["sync"].pop("service_role_key", None)
        config_data["sync"].pop("access_token", None)
        config_data["sync"].pop("refresh_token", None)
    if isinstance(config_data.get("ai"), dict):
        config_data["ai"].pop("api_key", None)

    return LocalDataExport(
        exported_at=datetime.now(UTC).isoformat(),
        tasks=tasks,
        config=config_data,
        apps=_read_optional_toml(settings.resolved_apps_file),
        automation=_read_optional_toml(settings.resolved_automation_file),
        workflows=_read_optional_toml(settings.resolved_workflows_file),
    )


def purge_local_tasks(task_repo: TaskRepository) -> int:
    """Permanently clear all local SQLite tasks and sync queue state."""
    return task_repo.purge_all()


def purge_local_activity(activity_repo: ActivityRepository) -> int:
    """Permanently clear all local SQLite activity sessions."""
    return activity_repo.purge_all()
