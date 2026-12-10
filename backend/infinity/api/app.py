"""FastAPI application factory and hardened loopback Uvicorn runner."""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import sys
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from infinity import __version__
from infinity.ai.gemini_client import AIProviderError
from infinity.api.events_ws import EventHub
from infinity.api.runtime import BackendRuntime
from infinity.api.schemas import (
    ActionResultResponse,
    ActivityCategory,
    ActivityKind,
    ActivityRuleRecord,
    ActivityRuleUpsertRequest,
    ActivitySessionRecord,
    AIModelInfo,
    AIStatus,
    AppInfo,
    AppUpsertRequest,
    AudioDeviceInfo,
    BrowserProfile,
    CommandRequest,
    CommandResponse,
    DailyActivitySummary,
    DeleteResponse,
    DiscoveredApp,
    FolderBookmark,
    FolderBookmarkUpsertRequest,
    GeminiKeyRequest,
    GmailShortcut,
    GmailShortcutUpsertRequest,
    HealthResponse,
    LocalDataExport,
    ManualActivityRequest,
    MicTestRequest,
    MicTestResponse,
    ModelDownloadResponse,
    ModelsStatusResponse,
    MonitoringPauseRequest,
    MonitoringStatus,
    NativeHostRegistration,
    OpenBrowserProfileRequest,
    PendingConfirmation,
    PlacementTemplateRequest,
    PurgeActivityResponse,
    PurgeDataRequest,
    PurgeDataResponse,
    RegisterExtensionRequest,
    SettingsPatchRequest,
    SettingsResponse,
    ShortcutsResponse,
    ShutdownResponse,
    StatusResponse,
    SyncLoginRequest,
    SyncStatus,
    TaskCreateRequest,
    TaskRecord,
    TasksResponse,
    TaskUpdateRequest,
    VoiceActionResponse,
    VoiceStateResponse,
    WebsiteBookmark,
    WebsiteBookmarkUpsertRequest,
    WorkflowDefinition,
    WorkflowRunResult,
    WorkflowUpsertRequest,
)
from infinity.api.security import (
    HostHeaderMiddleware,
    allowed_cors_origins,
    build_allowed_hosts,
    make_bearer_dependency,
)
from infinity.automation.app_registry import AppRegistryError
from infinity.config.settings import Settings
from infinity.database.task_repository import (
    TaskCategory,
    TaskPriority,
    TaskRecurrence,
    TaskStatus,
)
from infinity.sync.supabase_client import SupabaseError
from infinity.voice.microphone import MicrophoneError
from infinity.voice.model_manager import ModelNotFoundError

logger = logging.getLogger("infinity.api.app")

READY_PREFIX = "INFINITY_READY "


def create_app(
    runtime: BackendRuntime,
    token: str,
    *,
    allowed_hosts: set[str] | None = None,
) -> FastAPI:
    """Build the authenticated local FastAPI application."""
    if not token.strip():
        raise ValueError("API bearer token must not be empty.")

    hub = EventHub(runtime.events, token)

    @asynccontextmanager
    async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
        hub.attach(asyncio.get_running_loop())
        runtime.start_background_tasks()
        try:
            yield
        finally:
            await hub.close()
            runtime.shutdown()

    app = FastAPI(
        title="Infinity Local API",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=_lifespan,
    )

    hosts = allowed_hosts if allowed_hosts is not None else build_allowed_hosts()
    app.add_middleware(HostHeaderMiddleware, allowed_hosts=hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_cors_origins(runtime.settings.environment),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    auth_dep = Depends(make_bearer_dependency(token))

    @app.get("/api/v1/health", response_model=HealthResponse, dependencies=[auth_dep])
    async def get_health() -> HealthResponse:
        return runtime.health()

    @app.get("/api/v1/status", response_model=StatusResponse, dependencies=[auth_dep])
    async def get_status() -> StatusResponse:
        return runtime.status()

    @app.post("/api/v1/shutdown", response_model=ShutdownResponse, dependencies=[auth_dep])
    async def post_shutdown() -> ShutdownResponse:
        loop = asyncio.get_running_loop()
        loop.call_later(0.05, runtime.request_shutdown)
        return ShutdownResponse()

    @app.post("/api/v1/commands", response_model=CommandResponse, dependencies=[auth_dep])
    async def post_command(req: CommandRequest) -> CommandResponse:
        return await asyncio.to_thread(runtime.execute_command, req.text, speak=req.speak)

    @app.get("/api/v1/apps", response_model=list[AppInfo], dependencies=[auth_dep])
    async def get_apps() -> list[AppInfo]:
        return runtime.list_apps()

    @app.post("/api/v1/apps", response_model=AppInfo, dependencies=[auth_dep])
    async def post_app(req: AppUpsertRequest) -> AppInfo:
        try:
            return await asyncio.to_thread(runtime.upsert_app, req)
        except AppRegistryError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @app.delete("/api/v1/apps/{name}", response_model=DeleteResponse, dependencies=[auth_dep])
    async def delete_app(name: str) -> DeleteResponse:
        try:
            res = await asyncio.to_thread(runtime.delete_app, name)
        except AppRegistryError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.get(
        "/api/v1/apps/discover",
        response_model=list[DiscoveredApp],
        dependencies=[auth_dep],
    )
    async def get_discover_apps(include_store: bool = True) -> list[DiscoveredApp]:
        return await asyncio.to_thread(runtime.discover_apps, include_store=include_store)

    @app.get(
        "/api/v1/browsers/profiles",
        response_model=list[BrowserProfile],
        dependencies=[auth_dep],
    )
    async def get_browser_profiles() -> list[BrowserProfile]:
        return await asyncio.to_thread(runtime.list_browser_profiles)

    @app.post(
        "/api/v1/browsers/profiles/open",
        response_model=ActionResultResponse,
        dependencies=[auth_dep],
    )
    async def post_open_browser_profile(
        req: OpenBrowserProfileRequest,
    ) -> ActionResultResponse:
        return await asyncio.to_thread(runtime.open_browser_profile, req)

    @app.get("/api/v1/shortcuts", response_model=ShortcutsResponse, dependencies=[auth_dep])
    async def get_shortcuts() -> ShortcutsResponse:
        return runtime.list_shortcuts()

    @app.post(
        "/api/v1/shortcuts/websites",
        response_model=WebsiteBookmark,
        dependencies=[auth_dep],
    )
    async def post_website_bookmark(req: WebsiteBookmarkUpsertRequest) -> WebsiteBookmark:
        try:
            return await asyncio.to_thread(runtime.upsert_website_bookmark, req)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.delete(
        "/api/v1/shortcuts/websites/{bookmark_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_website_bookmark(bookmark_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_website_bookmark, bookmark_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.post(
        "/api/v1/shortcuts/websites/{bookmark_id}/open",
        response_model=ActionResultResponse,
        dependencies=[auth_dep],
    )
    async def post_open_website_bookmark(bookmark_id: str) -> ActionResultResponse:
        return await asyncio.to_thread(runtime.open_website_bookmark, bookmark_id)

    @app.post(
        "/api/v1/shortcuts/gmail",
        response_model=GmailShortcut,
        dependencies=[auth_dep],
    )
    async def post_gmail_shortcut(req: GmailShortcutUpsertRequest) -> GmailShortcut:
        return await asyncio.to_thread(runtime.upsert_gmail_shortcut, req)

    @app.delete(
        "/api/v1/shortcuts/gmail/{shortcut_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_gmail_shortcut(shortcut_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_gmail_shortcut, shortcut_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.post(
        "/api/v1/shortcuts/gmail/{shortcut_id}/open",
        response_model=ActionResultResponse,
        dependencies=[auth_dep],
    )
    async def post_open_gmail_shortcut(shortcut_id: str) -> ActionResultResponse:
        return await asyncio.to_thread(runtime.open_gmail_shortcut, shortcut_id)

    @app.post(
        "/api/v1/shortcuts/folders",
        response_model=FolderBookmark,
        dependencies=[auth_dep],
    )
    async def post_folder_bookmark(req: FolderBookmarkUpsertRequest) -> FolderBookmark:
        return await asyncio.to_thread(runtime.upsert_folder_bookmark, req)

    @app.delete(
        "/api/v1/shortcuts/folders/{bookmark_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_folder_bookmark(bookmark_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_folder_bookmark, bookmark_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.post(
        "/api/v1/shortcuts/folders/{bookmark_id}/open",
        response_model=ActionResultResponse,
        dependencies=[auth_dep],
    )
    async def post_open_folder_bookmark(bookmark_id: str) -> ActionResultResponse:
        return await asyncio.to_thread(runtime.open_folder_bookmark, bookmark_id)

    @app.get(
        "/api/v1/workflows",
        response_model=list[WorkflowDefinition],
        dependencies=[auth_dep],
    )
    async def get_workflows() -> list[WorkflowDefinition]:
        return runtime.list_workflows()

    @app.post(
        "/api/v1/workflows",
        response_model=WorkflowDefinition,
        dependencies=[auth_dep],
    )
    async def post_workflow(req: WorkflowUpsertRequest) -> WorkflowDefinition:
        return await asyncio.to_thread(runtime.upsert_workflow, req)

    @app.delete(
        "/api/v1/workflows/{workflow_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_workflow(workflow_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_workflow, workflow_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.post(
        "/api/v1/workflows/templates/placement",
        response_model=WorkflowDefinition,
        dependencies=[auth_dep],
    )
    async def post_placement_template(req: PlacementTemplateRequest) -> WorkflowDefinition:
        return await asyncio.to_thread(runtime.create_placement_template, req)

    @app.post(
        "/api/v1/workflows/{workflow_id}/run",
        response_model=WorkflowRunResult,
        dependencies=[auth_dep],
    )
    async def post_run_workflow(workflow_id: str) -> WorkflowRunResult:
        try:
            return await asyncio.to_thread(runtime.run_workflow, workflow_id)
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc

    @app.get("/api/v1/voice/state", response_model=VoiceStateResponse, dependencies=[auth_dep])
    async def get_voice_state() -> VoiceStateResponse:
        return runtime.voice_state()

    @app.post("/api/v1/voice/start", response_model=VoiceActionResponse, dependencies=[auth_dep])
    async def post_voice_start() -> VoiceActionResponse:
        return runtime.start_voice()

    @app.post("/api/v1/voice/stop", response_model=VoiceActionResponse, dependencies=[auth_dep])
    async def post_voice_stop() -> VoiceActionResponse:
        return await asyncio.to_thread(runtime.stop_voice)

    @app.post("/api/v1/voice/pause", response_model=VoiceActionResponse, dependencies=[auth_dep])
    async def post_voice_pause() -> VoiceActionResponse:
        return runtime.pause_voice()

    @app.post("/api/v1/voice/resume", response_model=VoiceActionResponse, dependencies=[auth_dep])
    async def post_voice_resume() -> VoiceActionResponse:
        return runtime.resume_voice()

    @app.post("/api/v1/voice/ptt", response_model=VoiceActionResponse, dependencies=[auth_dep])
    async def post_voice_ptt() -> VoiceActionResponse:
        return runtime.trigger_ptt()

    @app.get("/api/v1/audio/devices", response_model=list[AudioDeviceInfo], dependencies=[auth_dep])
    async def get_audio_devices() -> list[AudioDeviceInfo]:
        try:
            return await asyncio.to_thread(runtime.list_devices)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Unable to query audio devices: {exc}",
            ) from exc

    @app.post("/api/v1/audio/mic-test", response_model=MicTestResponse, dependencies=[auth_dep])
    async def post_mic_test(req: MicTestRequest) -> MicTestResponse:
        try:
            return await asyncio.to_thread(
                runtime.run_mic_test,
                device=req.device,
                seconds=req.seconds,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        except (ModelNotFoundError, MicrophoneError) as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

    @app.get(
        "/api/v1/models/status",
        response_model=ModelsStatusResponse,
        dependencies=[auth_dep],
    )
    async def get_models_status() -> ModelsStatusResponse:
        return runtime.models_status()

    @app.post(
        "/api/v1/models/download",
        response_model=ModelDownloadResponse,
        dependencies=[auth_dep],
    )
    async def post_models_download() -> ModelDownloadResponse:
        try:
            return await asyncio.to_thread(runtime.download_models)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Model download failed: {exc}",
            ) from exc

    @app.get("/api/v1/settings", response_model=SettingsResponse, dependencies=[auth_dep])
    async def get_settings() -> SettingsResponse:
        return runtime.settings_view()

    @app.patch("/api/v1/settings", response_model=SettingsResponse, dependencies=[auth_dep])
    async def patch_settings(req: SettingsPatchRequest) -> SettingsResponse:
        try:
            return await asyncio.to_thread(runtime.update_settings, req)
        except (ValidationError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.get("/api/v1/tasks", response_model=TasksResponse, dependencies=[auth_dep])
    async def list_tasks(
        task_status: Annotated[TaskStatus | None, Query(alias="status")] = None,
        priority: TaskPriority | None = None,
        category: TaskCategory | None = None,
        recurrence: TaskRecurrence | None = None,
        search: str | None = None,
    ) -> TasksResponse:
        return await asyncio.to_thread(
            runtime.list_tasks,
            status=task_status,
            priority=priority,
            category=category,
            recurrence=recurrence,
            search=search,
        )

    @app.post(
        "/api/v1/tasks",
        response_model=TaskRecord,
        status_code=status.HTTP_201_CREATED,
        dependencies=[auth_dep],
    )
    async def create_task(req: TaskCreateRequest) -> TaskRecord:
        try:
            return await asyncio.to_thread(runtime.create_task, req)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.patch("/api/v1/tasks/{task_id}", response_model=TaskRecord, dependencies=[auth_dep])
    async def update_task(task_id: str, req: TaskUpdateRequest) -> TaskRecord:
        try:
            return await asyncio.to_thread(runtime.update_task, task_id, req)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.post(
        "/api/v1/tasks/{task_id}/complete",
        response_model=TaskRecord,
        dependencies=[auth_dep],
    )
    async def complete_task(task_id: str) -> TaskRecord:
        try:
            return await asyncio.to_thread(runtime.complete_task, task_id)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app.post(
        "/api/v1/tasks/{task_id}/reopen",
        response_model=TaskRecord,
        dependencies=[auth_dep],
    )
    async def reopen_task(task_id: str) -> TaskRecord:
        try:
            return await asyncio.to_thread(runtime.reopen_task, task_id)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app.delete("/api/v1/tasks/{task_id}", response_model=TaskRecord, dependencies=[auth_dep])
    async def delete_task(task_id: str) -> TaskRecord:
        try:
            return await asyncio.to_thread(runtime.delete_task, task_id)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app.get("/api/v1/sync/status", response_model=SyncStatus, dependencies=[auth_dep])
    async def get_sync_status() -> SyncStatus:
        return await asyncio.to_thread(runtime.sync_status)

    @app.post("/api/v1/sync/login", response_model=SyncStatus, dependencies=[auth_dep])
    async def sync_login(req: SyncLoginRequest) -> SyncStatus:
        try:
            return await asyncio.to_thread(runtime.sync_login, req.email, req.password)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except SupabaseError as exc:
            code = (
                status.HTTP_401_UNAUTHORIZED
                if exc.status_code in {400, 401, 403}
                else status.HTTP_502_BAD_GATEWAY
            )
            raise HTTPException(status_code=code, detail=str(exc)) from exc

    @app.post("/api/v1/sync/logout", response_model=SyncStatus, dependencies=[auth_dep])
    async def sync_logout() -> SyncStatus:
        return await asyncio.to_thread(runtime.sync_logout)

    @app.post("/api/v1/sync/now", response_model=SyncStatus, dependencies=[auth_dep])
    async def sync_now() -> SyncStatus:
        try:
            return await asyncio.to_thread(runtime.sync_now)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except SupabaseError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc

    @app.get("/api/v1/data/export", response_model=LocalDataExport, dependencies=[auth_dep])
    async def export_data() -> LocalDataExport:
        return await asyncio.to_thread(runtime.export_data)

    @app.post(
        "/api/v1/data/purge-tasks",
        response_model=PurgeDataResponse,
        dependencies=[auth_dep],
    )
    async def purge_tasks(req: PurgeDataRequest) -> PurgeDataResponse:
        if not req.confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation is required before deleting all local tasks.",
            )
        return await asyncio.to_thread(runtime.purge_tasks)

    @app.get("/api/v1/ai/status", response_model=AIStatus, dependencies=[auth_dep])
    async def get_ai_status() -> AIStatus:
        return runtime.ai_status()

    @app.post("/api/v1/ai/key", response_model=AIStatus, dependencies=[auth_dep])
    async def post_ai_key(req: GeminiKeyRequest) -> AIStatus:
        try:
            return await asyncio.to_thread(runtime.set_ai_key, req.api_key, label=req.label)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.post("/api/v1/ai/keys/{key_id}/activate", response_model=AIStatus, dependencies=[auth_dep])
    async def post_activate_ai_key(key_id: str) -> AIStatus:
        try:
            return await asyncio.to_thread(runtime.activate_ai_key, key_id)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app.delete("/api/v1/ai/keys/{key_id}", response_model=AIStatus, dependencies=[auth_dep])
    async def delete_single_ai_key(key_id: str) -> AIStatus:
        try:
            return await asyncio.to_thread(runtime.remove_ai_key, key_id)
        except LookupError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @app.delete("/api/v1/ai/key", response_model=AIStatus, dependencies=[auth_dep])
    async def delete_ai_key() -> AIStatus:
        return await asyncio.to_thread(runtime.delete_ai_key)

    @app.post("/api/v1/ai/test", response_model=ActionResultResponse, dependencies=[auth_dep])
    async def post_ai_test() -> ActionResultResponse:
        return await asyncio.to_thread(runtime.test_ai_connection)

    @app.get("/api/v1/ai/models", response_model=list[AIModelInfo], dependencies=[auth_dep])
    async def get_ai_models() -> list[AIModelInfo]:
        try:
            return await asyncio.to_thread(runtime.list_ai_models)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except AIProviderError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc

    @app.get(
        "/api/v1/ai/confirmations",
        response_model=list[PendingConfirmation],
        dependencies=[auth_dep],
    )
    async def get_ai_confirmations() -> list[PendingConfirmation]:
        return runtime.list_ai_confirmations()

    @app.post(
        "/api/v1/ai/confirmations/{confirmation_id}/approve",
        response_model=CommandResponse,
        dependencies=[auth_dep],
    )
    async def post_approve_ai_confirmation(confirmation_id: str) -> CommandResponse:
        return await asyncio.to_thread(runtime.approve_ai_confirmation, confirmation_id)

    @app.post(
        "/api/v1/ai/confirmations/{confirmation_id}/reject",
        response_model=CommandResponse,
        dependencies=[auth_dep],
    )
    async def post_reject_ai_confirmation(confirmation_id: str) -> CommandResponse:
        return await asyncio.to_thread(runtime.reject_ai_confirmation, confirmation_id)

    @app.get(
        "/api/v1/monitoring/status",
        response_model=MonitoringStatus,
        dependencies=[auth_dep],
    )
    async def get_monitoring_status() -> MonitoringStatus:
        return runtime.monitoring_status()

    @app.post(
        "/api/v1/monitoring/consent",
        response_model=MonitoringStatus,
        dependencies=[auth_dep],
    )
    async def post_monitoring_consent() -> MonitoringStatus:
        return await asyncio.to_thread(runtime.grant_monitoring_consent)

    @app.post(
        "/api/v1/monitoring/pause",
        response_model=MonitoringStatus,
        dependencies=[auth_dep],
    )
    async def post_monitoring_pause(
        req: MonitoringPauseRequest | None = None,
    ) -> MonitoringStatus:
        minutes = req.minutes if req is not None else None
        return await asyncio.to_thread(runtime.pause_monitoring, minutes=minutes)

    @app.post(
        "/api/v1/monitoring/resume",
        response_model=MonitoringStatus,
        dependencies=[auth_dep],
    )
    async def post_monitoring_resume() -> MonitoringStatus:
        return await asyncio.to_thread(runtime.resume_monitoring)

    @app.get(
        "/api/v1/monitoring/summary",
        response_model=DailyActivitySummary,
        dependencies=[auth_dep],
    )
    async def get_monitoring_summary(
        target_date: Annotated[date | None, Query(alias="date")] = None,
    ) -> DailyActivitySummary:
        return await asyncio.to_thread(runtime.activity_summary, target_date)

    @app.get(
        "/api/v1/monitoring/sessions",
        response_model=list[ActivitySessionRecord],
        dependencies=[auth_dep],
    )
    async def get_monitoring_sessions(
        target_date: Annotated[date | None, Query(alias="date")] = None,
        kind: ActivityKind | None = None,
        category: ActivityCategory | None = None,
        limit: Annotated[int, Query(ge=1, le=5000)] = 500,
    ) -> list[ActivitySessionRecord]:
        return await asyncio.to_thread(
            runtime.list_activity_sessions,
            target_date=target_date,
            kind=kind,
            category=category,
            limit=limit,
        )

    @app.post(
        "/api/v1/monitoring/manual",
        response_model=ActivitySessionRecord,
        status_code=status.HTTP_201_CREATED,
        dependencies=[auth_dep],
    )
    async def post_manual_activity(req: ManualActivityRequest) -> ActivitySessionRecord:
        try:
            return await asyncio.to_thread(runtime.log_manual_activity, req)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.delete(
        "/api/v1/monitoring/sessions/{session_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_monitoring_session(session_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_activity_session, session_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.get(
        "/api/v1/monitoring/rules",
        response_model=list[ActivityRuleRecord],
        dependencies=[auth_dep],
    )
    async def get_monitoring_rules() -> list[ActivityRuleRecord]:
        return await asyncio.to_thread(runtime.list_activity_rules)

    @app.post(
        "/api/v1/monitoring/rules",
        response_model=ActivityRuleRecord,
        dependencies=[auth_dep],
    )
    async def post_monitoring_rule(req: ActivityRuleUpsertRequest) -> ActivityRuleRecord:
        try:
            return await asyncio.to_thread(runtime.upsert_activity_rule, req)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.delete(
        "/api/v1/monitoring/rules/{rule_id}",
        response_model=DeleteResponse,
        dependencies=[auth_dep],
    )
    async def delete_monitoring_rule(rule_id: str) -> DeleteResponse:
        res = await asyncio.to_thread(runtime.delete_activity_rule, rule_id)
        if not res.deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        return res

    @app.get(
        "/api/v1/monitoring/extension",
        response_model=NativeHostRegistration,
        dependencies=[auth_dep],
    )
    async def get_monitoring_extension() -> NativeHostRegistration:
        return await asyncio.to_thread(runtime.extension_registration_status)

    @app.post(
        "/api/v1/monitoring/extension/register",
        response_model=NativeHostRegistration,
        dependencies=[auth_dep],
    )
    async def post_register_monitoring_extension(
        req: RegisterExtensionRequest,
    ) -> NativeHostRegistration:
        try:
            return await asyncio.to_thread(runtime.register_browser_extension, req)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    @app.post(
        "/api/v1/monitoring/purge",
        response_model=PurgeActivityResponse,
        dependencies=[auth_dep],
    )
    async def post_purge_monitoring(req: PurgeDataRequest) -> PurgeActivityResponse:
        if not req.confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Confirmation is required before clearing activity history.",
            )
        return await asyncio.to_thread(runtime.purge_activity)

    @app.websocket("/api/v1/events")
    async def ws_events(websocket: WebSocket) -> None:
        await hub.handle_connection(websocket, runtime.snapshot)

    return app


def run_server(
    settings: Settings,
    token: str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> int:  # pragma: no cover
    """Bind strictly to loopback, emit INFINITY_READY JSON handshake, and serve Uvicorn."""
    if host != "127.0.0.1":
        raise ValueError("Infinity local API must bind strictly to 127.0.0.1.")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(128)
    bound_host, bound_port = sock.getsockname()

    server_ref: list[uvicorn.Server] = []

    def _trigger_exit() -> None:
        if server_ref:
            server_ref[0].should_exit = True

    runtime = BackendRuntime(
        settings,
        enable_os_monitors=True,
        on_shutdown_requested=_trigger_exit,
    )
    app = create_app(
        runtime,
        token,
        allowed_hosts=build_allowed_hosts(bound_port),
    )

    config = uvicorn.Config(
        app,
        host=bound_host,
        port=bound_port,
        log_config=None,
        access_log=False,
        lifespan="on",
    )
    server = uvicorn.Server(config)
    server_ref.append(server)

    def _emit_ready_when_started() -> None:
        while not server.started and not server.should_exit:
            threading.Event().wait(0.02)
        if server.started and not server.should_exit:
            ready_line = READY_PREFIX + json.dumps({"host": bound_host, "port": bound_port})
            print(ready_line, file=sys.stdout, flush=True)

    ready_thread = threading.Thread(target=_emit_ready_when_started, daemon=True)
    ready_thread.start()

    try:
        server.run(sockets=[sock])
    finally:
        sock.close()
    return 0
