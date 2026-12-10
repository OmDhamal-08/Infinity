"""Thread-safe runtime service coordinating Assistant, VoiceManager, and settings for the API."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

import numpy as np

from infinity import APP_NAME, __version__
from infinity.ai.gemini_client import GeminiProvider
from infinity.ai.schemas import AIModelInfo, AIStatus, PendingConfirmation
from infinity.api.schemas import (
    ActionResultResponse,
    ActivityCategory,
    ActivityItem,
    ActivityKind,
    ActivityRuleRecord,
    ActivityRuleUpsertRequest,
    ActivitySessionRecord,
    AISettingsView,
    AppInfo,
    AppUpsertRequest,
    AudioDeviceInfo,
    CommandResponse,
    DailyActivitySummary,
    DeleteResponse,
    DesktopSettingsView,
    FolderBookmarkUpsertRequest,
    GmailShortcutUpsertRequest,
    HealthResponse,
    LocalDataExport,
    ManualActivityRequest,
    MicTestResponse,
    ModelDownloadResponse,
    ModelsStatusResponse,
    MonitoringSettingsView,
    MonitoringStatus,
    NativeHostRegistration,
    OpenBrowserProfileRequest,
    PlacementTemplateRequest,
    PurgeActivityResponse,
    PurgeDataResponse,
    RegisterExtensionRequest,
    SettingsPatchRequest,
    SettingsResponse,
    ShortcutsResponse,
    StatusResponse,
    SyncSettingsView,
    SyncStatus,
    TaskCreateRequest,
    TaskRecord,
    TasksResponse,
    TaskUpdateRequest,
    VoiceActionResponse,
    VoiceLifecycleStatus,
    VoiceSettingsView,
    VoiceStateResponse,
    WebsiteBookmarkUpsertRequest,
    WorkflowUpsertRequest,
)
from infinity.automation.app_controller import AppController
from infinity.automation.app_discovery import DiscoveredApp, discover_installed_apps
from infinity.automation.app_registry import AppEntry, load_app_registry
from infinity.automation.automation_store import FolderBookmark, GmailShortcut, WebsiteBookmark
from infinity.automation.browser_controller import (
    BrowserController,
    BrowserProfile,
    discover_browser_profiles,
)
from infinity.automation.file_controller import FileController
from infinity.automation.workflow_engine import WorkflowDefinition, WorkflowRunResult
from infinity.config.paths import resolve_config_file
from infinity.config.settings import Settings
from infinity.config.writer import update_config_file
from infinity.core.assistant import Assistant
from infinity.core.bootstrap import build_core_components, build_voice_manager
from infinity.core.events import (
    SETTINGS_UPDATED,
    VOICE_RESPONSE,
    VOICE_STATE_CHANGED,
    VOICE_TRANSCRIPTION,
    EventBus,
)
from infinity.database.data_transfer import (
    export_local_data,
    purge_local_tasks,
)
from infinity.database.task_repository import (
    TaskCategory,
    TaskPriority,
    TaskRecurrence,
    TaskStatus,
)
from infinity.monitoring.native_installer import get_registration_status, register_native_host
from infinity.monitoring.pipe_server import NamedPipeServer
from infinity.monitoring.windows_monitor import MonitorLifecycle, WindowsMonitor
from infinity.sync.credentials import SecretStore
from infinity.sync.supabase_client import validate_supabase_url
from infinity.sync.sync_service import ClientFactory
from infinity.utils.logging import configure_logging
from infinity.voice.microphone import (
    AudioInputDevice,
    MicrophoneStream,
    list_input_devices,
    measure_audio_levels,
)
from infinity.voice.model_manager import ModelManager
from infinity.voice.speech_to_text import (
    SpeechToText,
    Transcription,
    build_initial_prompt,
    resolve_device,
    resolve_stt_model_name,
)
from infinity.voice.text_to_speech import create_tts
from infinity.voice.vad import SileroVad
from infinity.voice.voice_manager import VoiceState

logger = logging.getLogger("infinity.api.runtime")


class ManagedVoiceProtocol(Protocol):
    @property
    def state(self) -> VoiceState: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def pause(self) -> None: ...
    def resume(self) -> None: ...
    def trigger_listen(self) -> bool: ...


class ManagedSttProtocol(Protocol):
    @property
    def active_device(self) -> str: ...
    @property
    def active_model_name(self) -> str: ...
    def load(self) -> None: ...


VoiceFactory = Callable[
    [
        Settings,
        Assistant,
        EventBus,
        Callable[[Transcription], None],
        Callable[[str], None],
    ],
    tuple[ManagedVoiceProtocol, ManagedSttProtocol],
]

MicTestRunner = Callable[[Settings, int | str | None, float], MicTestResponse]
DeviceLister = Callable[[], list[AudioInputDevice]]


def _default_voice_factory(
    settings: Settings,
    assistant: Assistant,
    events: EventBus,
    on_transcription: Callable[[Transcription], None],
    on_response: Callable[[str], None],
) -> tuple[ManagedVoiceProtocol, ManagedSttProtocol]:  # pragma: no cover
    return build_voice_manager(
        settings,
        assistant,
        events,
        use_wake_word=True,
        on_transcription=on_transcription,
        on_response=on_response,
    )


def _default_mic_test_runner(
    settings: Settings,
    device: int | str | None,
    seconds: float,
) -> MicTestResponse:  # pragma: no cover
    target_device = device if device is not None else settings.voice.input_device
    duration_s = max(1.0, min(seconds, 10.0))
    target_frames = round((duration_s * 1000.0) / 80.0)

    model_manager = ModelManager(settings.resolved_model_dir)
    vad = SileroVad(model_manager.vad_path())
    app_names = load_app_registry(settings.resolved_apps_file).names()
    stt = SpeechToText(
        settings.voice,
        settings.resolved_model_dir,
        initial_prompt=build_initial_prompt(app_names),
    )
    stt.load()

    mic = MicrophoneStream(device=target_device)
    frames: list[np.ndarray] = []
    vad_probs: list[float] = []
    mic.start()
    try:
        for _ in range(target_frames):
            frame = mic.read(timeout=1.0)
            if frame is not None:
                frames.append(frame)
                vad_probs.append(vad.probability(frame))
    finally:
        mic.stop()

    if not frames:
        raise RuntimeError("No audio frames were captured from the selected microphone.")

    audio = np.concatenate(frames).astype(np.int16, copy=False)
    stats = measure_audio_levels(audio)
    max_vad = max(vad_probs) if vad_probs else 0.0
    speech_frames = sum(1 for p in vad_probs if p >= settings.voice.vad_threshold)
    transcription = stt.transcribe(audio)

    warning: str | None = None
    if stats.peak < 0.01:
        warning = (
            "Audio is nearly silent. Check Windows microphone volume or choose another device."
        )

    return MicTestResponse(
        capture_rate=mic.capture_rate,
        frames_captured=len(frames),
        rms=round(stats.rms, 5),
        rms_dbfs=round(stats.rms_dbfs, 1),
        peak=round(stats.peak, 5),
        peak_dbfs=round(stats.peak_dbfs, 1),
        max_vad_prob=round(max_vad, 3),
        speech_frames=speech_frames,
        total_frames=len(vad_probs),
        vad_threshold=settings.voice.vad_threshold,
        transcript=transcription.text,
        avg_logprob=round(transcription.avg_logprob, 3),
        no_speech_prob=round(transcription.no_speech_prob, 3),
        is_low_confidence=transcription.is_low_confidence,
        stt_model=stt.active_model_name,
        stt_device=stt.active_device,
        warning=warning,
    )


class BackendRuntime:
    """Manages backend lifecycle, voice pipeline state, and API operations."""

    def __init__(
        self,
        settings: Settings,
        *,
        events: EventBus | None = None,
        voice_factory: VoiceFactory | None = None,
        mic_test_runner: MicTestRunner | None = None,
        device_lister: DeviceLister | None = None,
        app_controller: AppController | None = None,
        browser_controller: BrowserController | None = None,
        file_controller: FileController | None = None,
        app_discoverer: Callable[[set[str], bool], list[DiscoveredApp]] | None = None,
        profile_discoverer: Callable[[], list[BrowserProfile]] | None = None,
        secret_store: SecretStore | None = None,
        sync_client_factory: ClientFactory | None = None,
        ai_secret_store: SecretStore | None = None,
        gemini_provider: GeminiProvider | None = None,
        windows_monitor: MonitorLifecycle | None = None,
        pipe_server: MonitorLifecycle | None = None,
        enable_os_monitors: bool = False,
        on_shutdown_requested: Callable[[], None] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._started_at = time.monotonic()
        self._settings = settings
        resolved_profile_discoverer = profile_discoverer or discover_browser_profiles
        components = build_core_components(
            settings,
            events=events,
            app_controller=app_controller,
            browser_controller=browser_controller,
            file_controller=file_controller,
            profile_discoverer=resolved_profile_discoverer,
            secret_store=secret_store,
            sync_client_factory=sync_client_factory,
            ai_secret_store=ai_secret_store,
            gemini_provider=gemini_provider,
        )
        self._assistant = components.assistant
        self._events = components.events
        self._db = components.db
        self._task_repo = components.task_repo
        self._task_service = components.task_service
        self._activity_repo = components.activity_repo
        self._activity_service = components.activity_service
        self._sync_service = components.sync_service
        self._app_store = components.app_store
        self._automation_store = components.automation_store
        self._browser_controller = components.browser_controller
        self._file_controller = components.file_controller
        self._workflow_store = components.workflow_store
        self._workflow_engine = components.workflow_engine
        self._ai_key_store = components.ai_key_store
        self._ai_permissions = components.ai_permissions
        self._agent = components.agent
        self._voice_factory = voice_factory or _default_voice_factory
        self._mic_test_runner = mic_test_runner or _default_mic_test_runner
        self._device_lister = device_lister or list_input_devices
        self._app_discoverer = app_discoverer or (
            lambda registered, include_store: discover_installed_apps(
                registered, include_store=include_store
            )
        )
        self._profile_discoverer = resolved_profile_discoverer
        self._on_shutdown_requested = on_shutdown_requested

        self._voice_manager: ManagedVoiceProtocol | None = None
        self._stt: ManagedSttProtocol | None = None
        self._voice_status: VoiceLifecycleStatus = "standby"
        self._voice_error: str | None = None
        self._voice_loader_thread: threading.Thread | None = None
        self._voice_generation = 0
        self._activity: deque[ActivityItem] = deque(maxlen=100)
        self._last_voice_transcript: str | None = None
        self._rollover_stop = threading.Event()
        self._rollover_thread: threading.Thread | None = None
        self._enable_os_monitors = enable_os_monitors
        self._windows_monitor: MonitorLifecycle | None = windows_monitor
        self._pipe_server: MonitorLifecycle | None = pipe_server

        self._events.subscribe(VOICE_STATE_CHANGED, self._on_voice_state_event)

    @property
    def events(self) -> EventBus:
        return self._events

    @property
    def settings(self) -> Settings:
        with self._lock:
            return self._settings

    def start_background_tasks(self) -> None:
        """Start optional background services configured for desktop launch."""
        self._task_service.rollover_daily_tasks()
        self._activity_service.prune_expired()
        self._start_daily_rollover_loop()
        self._sync_service.start_scheduler()
        self._sync_monitors_lifecycle()
        if self.settings.desktop.auto_start_voice:
            logger.info("Auto-starting voice pipeline per desktop settings.")
            self.start_voice()

    def _sync_monitors_lifecycle(self) -> None:
        settings = self.settings
        if (
            not self._enable_os_monitors
            and self._windows_monitor is None
            and self._pipe_server is None
        ):
            return
        if self._enable_os_monitors:
            if self._pipe_server is None:
                self._pipe_server = NamedPipeServer(self._activity_service.on_browser_event)
            if self._windows_monitor is None:
                self._windows_monitor = WindowsMonitor(
                    self._activity_service,
                    idle_threshold_s_fn=lambda: self.settings.monitoring.idle_threshold_s,
                    track_titles_fn=lambda: self.settings.monitoring.track_window_titles,
                )
        if self._pipe_server is not None:
            self._pipe_server.start()
        if self._windows_monitor is not None:
            if settings.monitoring.consent_granted:
                self._windows_monitor.start()
            else:
                self._windows_monitor.stop()

    def _start_daily_rollover_loop(self) -> None:
        with self._lock:
            if self._rollover_thread is not None and self._rollover_thread.is_alive():
                return
            self._rollover_stop.clear()
            self._rollover_thread = threading.Thread(
                target=self._daily_rollover_loop,
                name="infinity-daily-rollover",
                daemon=True,
            )
            self._rollover_thread.start()

    def _daily_rollover_loop(self) -> None:  # pragma: no cover
        while not self._rollover_stop.wait(60.0):
            try:
                self._task_service.rollover_daily_tasks()
            except Exception:
                logger.warning("Daily task rollover check failed.", exc_info=True)

    def _on_voice_state_event(self, _event: str, payload: dict[str, Any]) -> None:
        raw_state = payload.get("state")
        if not isinstance(raw_state, str):
            return
        with self._lock:
            # Keep standby when stop_voice() explicitly tore down the pipeline.
            if raw_state == "stopped" and self._voice_manager is None:
                return
            if raw_state in {
                "standby",
                "loading",
                "idle",
                "capturing",
                "transcribing",
                "processing",
                "speaking",
                "paused",
                "stopped",
                "error",
            }:
                self._voice_status = raw_state  # type: ignore[assignment]

    def _handle_voice_transcription(self, tr: Transcription) -> None:
        with self._lock:
            self._last_voice_transcript = tr.text
        self._events.publish(
            VOICE_TRANSCRIPTION,
            {
                "text": tr.text,
                "avg_logprob": round(tr.avg_logprob, 3),
                "no_speech_prob": round(tr.no_speech_prob, 3),
                "is_low_confidence": tr.is_low_confidence,
            },
        )

    def _handle_voice_response(self, message: str) -> None:
        with self._lock:
            input_text = self._last_voice_transcript
            self._last_voice_transcript = None
            item = ActivityItem(
                id=uuid.uuid4().hex[:12],
                timestamp=datetime.now(UTC).isoformat(),
                source="voice",
                input_text=input_text,
                response_text=message,
                intent="voice_command",
                success=True,
            )
            self._activity.appendleft(item)
        self._events.publish(
            VOICE_RESPONSE,
            {
                "message": message,
                "activity": item.model_dump(),
            },
        )

    def _publish_voice_status(
        self,
        new_state: VoiceLifecycleStatus,
        *,
        error: str | None = None,
    ) -> None:
        with self._lock:
            previous = self._voice_status
            self._voice_status = new_state
            self._voice_error = error
        payload: dict[str, Any] = {"previous": previous, "state": new_state}
        if error is not None:
            payload["error"] = error
        self._events.publish(VOICE_STATE_CHANGED, payload)

    def voice_state(self) -> VoiceStateResponse:
        with self._lock:
            settings = self._settings
            device, compute = resolve_device(settings.voice.stt_device)
            configured_model = resolve_stt_model_name(settings.voice)
            active_model = (
                self._stt.active_model_name if self._stt is not None else configured_model
            )
            active_device = self._stt.active_device if self._stt is not None else device
            running = self._voice_status not in {"standby", "stopped", "error"}
            return VoiceStateResponse(
                state=self._voice_status,
                running=running,
                stt_model=active_model,
                stt_device=active_device,
                stt_compute_type=compute,
                tts_engine=settings.voice.tts_engine,
                wake_word_engine=settings.voice.wake_word_engine,
                error=self._voice_error,
            )

    def health(self) -> HealthResponse:
        return HealthResponse(
            app=APP_NAME,
            version=__version__,
            voice_state=self.voice_state().state,
        )

    def models_status(self) -> ModelsStatusResponse:
        settings = self.settings
        manager = ModelManager(settings.resolved_model_dir)
        stt_model = resolve_stt_model_name(settings.voice)
        statuses = manager.status(
            wake_word=settings.voice.wake_word_model,
            wake_word_engine=settings.voice.wake_word_engine,
            whisper_model=stt_model,
            piper_voice=settings.voice.piper_voice,
        )
        return ModelsStatusResponse(
            model_dir=str(settings.resolved_model_dir),
            models=statuses,
            all_ready=all(statuses.values()),
        )

    def download_models(self) -> ModelDownloadResponse:  # pragma: no cover
        settings = self.settings
        manager = ModelManager(settings.resolved_model_dir)
        stt_model = resolve_stt_model_name(settings.voice)
        if settings.voice.wake_word_engine == "openwakeword":
            manager.ensure_wake_word(settings.voice.wake_word_model)
        else:
            manager.ensure_vad()
        manager.ensure_whisper(stt_model)
        if settings.voice.tts_engine == "piper":
            manager.ensure_piper_voice(settings.voice.piper_voice)

        status = self.models_status()
        return ModelDownloadResponse(
            model_dir=status.model_dir,
            models=status.models,
            all_ready=status.all_ready,
            message="All required local voice models are ready.",
        )

    def status(self) -> StatusResponse:
        with self._lock:
            settings = self._settings
            recent = list(self._activity)
        models = self.models_status().models
        return StatusResponse(
            app=APP_NAME,
            version=__version__,
            environment=settings.environment,
            uptime_s=round(time.monotonic() - self._started_at, 2),
            config_file=str(resolve_config_file()),
            apps_file=str(settings.resolved_apps_file),
            data_dir=str(settings.resolved_data_dir),
            log_dir=str(settings.resolved_log_dir),
            model_dir=str(settings.resolved_model_dir),
            voice=self.voice_state(),
            models=models,
            recent_activity=recent,
        )

    def snapshot(self) -> dict[str, Any]:
        """Return initial state payload pushed immediately after WebSocket auth."""
        return {
            "voice": self.voice_state().model_dump(),
            "tasks_summary": self._task_service.summary().model_dump(),
            "sync_status": self._sync_service.status().model_dump(),
            "ai_status": self.ai_status().model_dump(),
            "monitoring_status": self._activity_service.status().model_dump(mode="json"),
            "recent_activity": [item.model_dump() for item in list(self._activity)[:20]],
        }

    def list_apps(self) -> list[AppInfo]:
        records = self._app_store.list_records()
        return [
            AppInfo(
                name=rec.name,
                aliases=list(rec.aliases),
                category=rec.category,
                launch_type=rec.launch_type,
                target=rec.target,
                args=list(rec.args),
                automation_allowed=rec.automation_allowed,
                verify=rec.verify,
                source=rec.source,
                is_override=rec.is_override,
            )
            for rec in records
        ]

    def upsert_app(self, req: AppUpsertRequest) -> AppInfo:
        rec = self._app_store.upsert_app(AppEntry.model_validate(req.model_dump()))
        return AppInfo(
            name=rec.name,
            aliases=list(rec.aliases),
            category=rec.category,
            launch_type=rec.launch_type,
            target=rec.target,
            args=list(rec.args),
            automation_allowed=rec.automation_allowed,
            verify=rec.verify,
            source=rec.source,
            is_override=rec.is_override,
        )

    def delete_app(self, name: str) -> DeleteResponse:
        removed = self._app_store.delete_user_app(name)
        msg = f"Removed custom entry for '{name}'." if removed else f"App '{name}' not found."
        return DeleteResponse(deleted=removed, message=msg)

    def discover_apps(self, *, include_store: bool = True) -> list[DiscoveredApp]:
        registered = {name.lower() for name in self._app_store.names()}
        return self._app_discoverer(registered, include_store)

    def list_browser_profiles(self) -> list[BrowserProfile]:
        return self._profile_discoverer()

    def open_browser_profile(self, req: OpenBrowserProfileRequest) -> ActionResultResponse:
        if req.open_gmail:
            res = self._browser_controller.open_gmail(
                account_index=req.account_index,
                browser=req.browser,
                profile_directory=req.profile_directory,
            )
        else:
            res = self._browser_controller.open_profile(
                req.browser,
                profile_directory=req.profile_directory,
            )
        return ActionResultResponse(success=res.success, message=res.message, data=res.model_dump())

    def list_shortcuts(self) -> ShortcutsResponse:
        return ShortcutsResponse(
            gmail_shortcuts=self._automation_store.list_gmail_shortcuts(),
            website_bookmarks=self._automation_store.list_website_bookmarks(),
            folder_bookmarks=self._automation_store.list_folder_bookmarks(),
        )

    def upsert_website_bookmark(self, req: WebsiteBookmarkUpsertRequest) -> WebsiteBookmark:
        return self._automation_store.upsert_website_bookmark(
            bookmark_id=req.id,
            name=req.name,
            aliases=req.aliases,
            url=req.url,
            browser=req.browser,
            profile_directory=req.profile_directory,
        )

    def delete_website_bookmark(self, bookmark_id: str) -> DeleteResponse:
        removed = self._automation_store.delete_website_bookmark(bookmark_id)
        msg = (
            "Website bookmark deleted."
            if removed
            else f"Website bookmark '{bookmark_id}' not found."
        )
        return DeleteResponse(deleted=removed, message=msg)

    def open_website_bookmark(self, bookmark_id: str) -> ActionResultResponse:
        bookmark = self._automation_store.get_website_bookmark(bookmark_id)
        if bookmark is None:
            return ActionResultResponse(
                success=False,
                message=f"Website bookmark '{bookmark_id}' not found.",
            )
        res = self._browser_controller.open_profile(
            bookmark.browser,
            profile_directory=bookmark.profile_directory,
            urls=[bookmark.url],
        )
        msg = f"Opened {bookmark.name}." if res.success else res.message
        return ActionResultResponse(success=res.success, message=msg, data=res.model_dump())

    def upsert_gmail_shortcut(self, req: GmailShortcutUpsertRequest) -> GmailShortcut:
        return self._automation_store.upsert_gmail_shortcut(
            shortcut_id=req.id,
            name=req.name,
            aliases=req.aliases,
            browser=req.browser,
            profile_directory=req.profile_directory,
            account_index=req.account_index,
        )

    def delete_gmail_shortcut(self, shortcut_id: str) -> DeleteResponse:
        removed = self._automation_store.delete_gmail_shortcut(shortcut_id)
        msg = "Gmail shortcut deleted." if removed else f"Gmail shortcut '{shortcut_id}' not found."
        return DeleteResponse(deleted=removed, message=msg)

    def open_gmail_shortcut(self, shortcut_id: str) -> ActionResultResponse:
        shortcut = self._automation_store.get_gmail_shortcut(shortcut_id)
        if shortcut is None:
            return ActionResultResponse(
                success=False,
                message=f"Gmail shortcut '{shortcut_id}' not found.",
            )
        res = self._browser_controller.open_gmail(
            account_index=shortcut.account_index,
            browser=shortcut.browser,
            profile_directory=shortcut.profile_directory,
        )
        msg = f"Opened {shortcut.name}." if res.success else res.message
        return ActionResultResponse(success=res.success, message=msg, data=res.model_dump())

    def upsert_folder_bookmark(self, req: FolderBookmarkUpsertRequest) -> FolderBookmark:
        return self._automation_store.upsert_folder_bookmark(
            bookmark_id=req.id,
            name=req.name,
            aliases=req.aliases,
            path=req.path,
        )

    def delete_folder_bookmark(self, bookmark_id: str) -> DeleteResponse:
        removed = self._automation_store.delete_folder_bookmark(bookmark_id)
        msg = (
            "Folder bookmark deleted." if removed else f"Folder bookmark '{bookmark_id}' not found."
        )
        return DeleteResponse(deleted=removed, message=msg)

    def open_folder_bookmark(self, bookmark_id: str) -> ActionResultResponse:
        bookmark = self._automation_store.get_folder_bookmark(bookmark_id)
        if bookmark is None:
            return ActionResultResponse(
                success=False,
                message=f"Folder bookmark '{bookmark_id}' not found.",
            )
        res = self._file_controller.open_folder(
            bookmark.path,
            bookmarks=self._automation_store.folder_bookmark_map(),
        )
        return ActionResultResponse(success=res.success, message=res.message, data=res.model_dump())

    def list_workflows(self) -> list[WorkflowDefinition]:
        return self._workflow_store.list_workflows()

    def upsert_workflow(self, req: WorkflowUpsertRequest) -> WorkflowDefinition:
        wf = WorkflowDefinition(
            id=req.id or req.name.lower().replace(" ", "-"),
            name=req.name,
            aliases=req.aliases,
            description=req.description,
            stop_on_error=req.stop_on_error,
            steps=req.steps,
        )
        return self._workflow_store.upsert_workflow(wf)

    def delete_workflow(self, workflow_id: str) -> DeleteResponse:
        removed = self._workflow_store.delete_workflow(workflow_id)
        msg = "Workflow deleted." if removed else f"Workflow '{workflow_id}' not found."
        return DeleteResponse(deleted=removed, message=msg)

    def create_placement_template(self, req: PlacementTemplateRequest) -> WorkflowDefinition:
        return self._workflow_store.create_placement_template(
            profile_directory=req.profile_directory,
            gmail_account_index=req.gmail_account_index,
            workspace_folder=req.workspace_folder,
        )

    def run_workflow(self, workflow_id: str) -> WorkflowRunResult:
        workflow = self._workflow_store.get_workflow(workflow_id)
        if workflow is None:
            raise KeyError(f"Workflow '{workflow_id}' not found.")
        run_res = self._workflow_engine.run(workflow)
        item = ActivityItem(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.now(UTC).isoformat(),
            source="system",
            input_text=f"Workflow: {workflow.name}",
            response_text=run_res.message,
            intent="run_workflow",
            success=run_res.success,
        )
        with self._lock:
            self._activity.appendleft(item)
        self._events.publish(
            VOICE_RESPONSE,
            {"message": run_res.message, "activity": item.model_dump()},
        )
        return run_res

    def list_devices(self) -> list[AudioDeviceInfo]:
        devices = self._device_lister()
        return [
            AudioDeviceInfo(
                index=dev.index,
                name=dev.name,
                max_input_channels=dev.max_input_channels,
                default_samplerate=dev.default_samplerate,
                host_api=dev.host_api,
                is_default=dev.is_default,
            )
            for dev in devices
        ]

    def execute_command(self, text: str, *, speak: bool = False) -> CommandResponse:
        result = self._assistant.handle_text(text)

        intent_name = result.intent or "unknown"
        item = ActivityItem(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.now(UTC).isoformat(),
            source="text",
            input_text=text.strip(),
            response_text=result.message,
            intent=intent_name,
            success=result.success,
        )
        with self._lock:
            self._activity.appendleft(item)

        self._events.publish(
            VOICE_RESPONSE,
            {
                "message": result.message,
                "activity": item.model_dump(),
            },
        )

        if result.control == "pause":
            self.pause_voice()
        elif result.control == "shutdown":
            self.stop_voice()

        if speak:
            self._speak_async(result.message)

        return CommandResponse(
            success=result.success,
            message=result.message,
            intent=intent_name,
            control=result.control,
            data=result.data,
        )

    def _speak_async(self, message: str) -> None:  # pragma: no cover
        settings = self.settings

        def _worker() -> None:
            try:
                tts = create_tts(settings.voice, ModelManager(settings.resolved_model_dir))
                tts.speak(message)
            except Exception:
                logger.warning("TTS playback failed for text command.", exc_info=True)

        threading.Thread(target=_worker, name="infinity-tts", daemon=True).start()

    def start_voice(self) -> VoiceActionResponse:
        with self._lock:
            if self._voice_status in {
                "loading",
                "idle",
                "capturing",
                "transcribing",
                "processing",
                "speaking",
            }:
                return VoiceActionResponse(
                    accepted=True,
                    message="Voice pipeline is already running.",
                    voice=self.voice_state(),
                )
            if self._voice_status == "paused" and self._voice_manager is not None:
                self._voice_manager.resume()
                return VoiceActionResponse(
                    accepted=True,
                    message="Resumed voice listening.",
                    voice=self.voice_state(),
                )

            self._voice_generation += 1
            generation = self._voice_generation
            settings_snapshot = self._settings

        self._publish_voice_status("loading", error=None)

        def _loader() -> None:
            try:
                manager, stt = self._voice_factory(
                    settings_snapshot,
                    self._assistant,
                    self._events,
                    self._handle_voice_transcription,
                    self._handle_voice_response,
                )
                stt.load()
                with self._lock:
                    if generation != self._voice_generation:
                        manager.stop()
                        return
                    self._voice_manager = manager
                    self._stt = stt
                manager.start()
            except Exception as exc:
                logger.exception("Failed to initialize voice pipeline.")
                with self._lock:
                    if generation != self._voice_generation:
                        return
                    self._voice_manager = None
                    self._stt = None
                self._publish_voice_status("error", error=str(exc))

        loader_thread = threading.Thread(
            target=_loader,
            name="infinity-voice-loader",
            daemon=True,
        )
        with self._lock:
            self._voice_loader_thread = loader_thread
        loader_thread.start()

        return VoiceActionResponse(
            accepted=True,
            message="Starting voice pipeline...",
            voice=self.voice_state(),
        )

    def stop_voice(self) -> VoiceActionResponse:
        with self._lock:
            self._voice_generation += 1
            manager = self._voice_manager
            self._voice_manager = None
            self._stt = None

        if manager is not None:
            try:
                manager.stop()
            except Exception:
                logger.warning("Error stopping VoiceManager.", exc_info=True)

        self._publish_voice_status("standby", error=None)
        return VoiceActionResponse(
            accepted=True,
            message="Voice pipeline stopped.",
            voice=self.voice_state(),
        )

    def pause_voice(self) -> VoiceActionResponse:
        with self._lock:
            manager = self._voice_manager
        if manager is None:
            return VoiceActionResponse(
                accepted=False,
                message="Voice pipeline is not running.",
                voice=self.voice_state(),
            )
        manager.pause()
        return VoiceActionResponse(
            accepted=True,
            message="Voice listening paused.",
            voice=self.voice_state(),
        )

    def resume_voice(self) -> VoiceActionResponse:
        with self._lock:
            manager = self._voice_manager
        if manager is None:
            return self.start_voice()
        manager.resume()
        return VoiceActionResponse(
            accepted=True,
            message="Voice listening resumed.",
            voice=self.voice_state(),
        )

    def trigger_ptt(self) -> VoiceActionResponse:
        with self._lock:
            manager = self._voice_manager
        if manager is None:
            return VoiceActionResponse(
                accepted=False,
                message="Start the voice pipeline before using Push-to-Talk.",
                voice=self.voice_state(),
            )
        triggered = manager.trigger_listen()
        msg = "Listening for command..." if triggered else "Voice assistant is busy."
        return VoiceActionResponse(accepted=triggered, message=msg, voice=self.voice_state())

    def run_mic_test(
        self,
        *,
        device: int | str | None = None,
        seconds: float = 3.0,
    ) -> MicTestResponse:
        with self._lock:
            if self._voice_status not in {"standby", "stopped", "error", "paused"}:
                raise RuntimeError(
                    "Pause or stop voice listening before running a microphone test."
                )
            settings_snapshot = self._settings
        return self._mic_test_runner(settings_snapshot, device, seconds)

    def settings_view(self, *, restart_required_for_voice: bool = False) -> SettingsResponse:
        settings = self.settings
        return SettingsResponse(
            environment=settings.environment,
            log_level=settings.log_level,
            voice=VoiceSettingsView(
                input_device=settings.voice.input_device,
                wake_word_engine=settings.voice.wake_word_engine,
                wake_word_model=settings.voice.wake_word_model,
                wake_phrases=list(settings.voice.wake_phrases),
                wake_word_threshold=settings.voice.wake_word_threshold,
                wake_chime_enabled=settings.voice.wake_chime_enabled,
                vad_threshold=settings.voice.vad_threshold,
                speech_start_ms=settings.voice.speech_start_ms,
                silence_end_ms=settings.voice.silence_end_ms,
                no_speech_timeout_s=settings.voice.no_speech_timeout_s,
                max_utterance_s=settings.voice.max_utterance_s,
                stt_model=settings.voice.stt_model,
                stt_device=settings.voice.stt_device,
                stt_compute_type=settings.voice.stt_compute_type,
                stt_language=settings.voice.stt_language,
                audio_normalize=settings.voice.audio_normalize,
                tts_engine=settings.voice.tts_engine,
                piper_voice=settings.voice.piper_voice,
            ),
            desktop=DesktopSettingsView(
                theme=settings.desktop.theme,
                auto_start_voice=settings.desktop.auto_start_voice,
                minimize_to_tray=settings.desktop.minimize_to_tray,
                notifications_enabled=settings.desktop.notifications_enabled,
            ),
            sync=SyncSettingsView(
                enabled=settings.sync.enabled,
                supabase_url=settings.sync.supabase_url,
                supabase_anon_key=settings.sync.supabase_anon_key,
                auto_sync_interval_s=settings.sync.auto_sync_interval_s,
            ),
            ai=AISettingsView(
                enabled=settings.ai.enabled,
                model=settings.ai.model,
                confirmation_mode=settings.ai.confirmation_mode,
                max_plan_steps=settings.ai.max_plan_steps,
                timeout_s=settings.ai.timeout_s,
                temperature=settings.ai.temperature,
                privacy_notice_acknowledged=settings.ai.privacy_notice_acknowledged,
            ),
            monitoring=MonitoringSettingsView(
                consent_granted=settings.monitoring.consent_granted,
                enabled=settings.monitoring.enabled,
                track_window_titles=settings.monitoring.track_window_titles,
                idle_threshold_s=settings.monitoring.idle_threshold_s,
                min_session_s=settings.monitoring.min_session_s,
                browser_extension_enabled=settings.monitoring.browser_extension_enabled,
                browser_extension_id=settings.monitoring.browser_extension_id,
                retention_days=settings.monitoring.retention_days,
            ),
            restart_required_for_voice=restart_required_for_voice,
        )

    def update_settings(self, patch: SettingsPatchRequest) -> SettingsResponse:
        raw_updates = patch.model_dump(exclude_unset=True)
        voice_changed = "voice" in raw_updates and bool(raw_updates["voice"])
        sync_updates = raw_updates.get("sync")
        if isinstance(sync_updates, dict) and "supabase_url" in sync_updates:
            candidate_url = str(sync_updates["supabase_url"] or "").strip()
            sync_updates["supabase_url"] = (
                validate_supabase_url(candidate_url) if candidate_url else ""
            )

        updated_settings = update_config_file(raw_updates)
        configure_logging(updated_settings)

        with self._lock:
            self._settings = updated_settings
            self._app_store.reload()
            self._automation_store.reload()
            self._workflow_store.reload()
            voice_active = self._voice_status not in {"standby", "stopped", "error"}

        self._sync_service.update_settings(updated_settings)
        self._agent.update_settings(updated_settings.ai)
        self._activity_service.update_settings(updated_settings.monitoring)
        self._sync_monitors_lifecycle()
        response = self.settings_view(restart_required_for_voice=voice_changed and voice_active)
        self._events.publish(SETTINGS_UPDATED, response.model_dump())
        return response

    def list_tasks(
        self,
        *,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        category: TaskCategory | None = None,
        recurrence: TaskRecurrence | None = None,
        search: str | None = None,
    ) -> TasksResponse:
        return TasksResponse(
            tasks=self._task_service.list_tasks(
                status=status,
                priority=priority,
                category=category,
                recurrence=recurrence,
                search=search,
            ),
            summary=self._task_service.summary(),
        )

    def create_task(self, req: TaskCreateRequest) -> TaskRecord:
        return self._task_service.create_task(
            title=req.title,
            description=req.description,
            status=req.status,
            priority=req.priority,
            category=req.category,
            recurrence=req.recurrence,
            due_at=req.due_at,
            estimated_minutes=req.estimated_minutes,
        )

    def update_task(self, task_id: str, req: TaskUpdateRequest) -> TaskRecord:
        task = self._task_service.update_task(
            task_id,
            title=req.title,
            description=req.description,
            status=req.status,
            priority=req.priority,
            category=req.category,
            recurrence=req.recurrence,
            due_at=req.due_at,
            clear_due_at=req.clear_due_at,
            estimated_minutes=req.estimated_minutes,
            clear_estimated_minutes=req.clear_estimated_minutes,
        )
        if task is None:
            raise LookupError(f"Task '{task_id}' was not found.")
        return task

    def complete_task(self, task_id: str) -> TaskRecord:
        task = self._task_service.complete_task(task_id)
        if task is None:
            raise LookupError(f"Task '{task_id}' was not found.")
        return task

    def reopen_task(self, task_id: str) -> TaskRecord:
        task = self._task_service.reopen_task(task_id)
        if task is None:
            raise LookupError(f"Task '{task_id}' was not found.")
        return task

    def delete_task(self, task_id: str) -> TaskRecord:
        task = self._task_service.delete_task(task_id)
        if task is None:
            raise LookupError(f"Task '{task_id}' was not found.")
        return task

    def sync_status(self) -> SyncStatus:
        return self._sync_service.status()

    def sync_login(self, email: str, password: str) -> SyncStatus:
        return self._sync_service.sign_in(email, password)

    def sync_logout(self) -> SyncStatus:
        return self._sync_service.sign_out()

    def sync_now(self) -> SyncStatus:
        return self._sync_service.sync_now()

    def export_data(self) -> LocalDataExport:
        return export_local_data(self.settings, self._task_repo)

    def purge_tasks(self) -> PurgeDataResponse:
        deleted = purge_local_tasks(self._task_repo)
        self._task_service.notify_changed(action="purged")
        return PurgeDataResponse(
            deleted_count=deleted,
            summary=self._task_service.summary(),
        )

    def ai_status(self) -> AIStatus:
        return self._agent.status()

    def set_ai_key(self, api_key: str, *, label: str = "") -> AIStatus:
        self._ai_key_store.add_key(api_key, label=label)
        self._agent.clear_error()
        return self._agent.status()

    def activate_ai_key(self, key_id: str) -> AIStatus:
        self._ai_key_store.set_active_key(key_id)
        self._agent.clear_error()
        return self._agent.status()

    def remove_ai_key(self, key_id: str) -> AIStatus:
        removed = self._ai_key_store.remove_key(key_id)
        if not removed:
            raise LookupError(f"API key '{key_id}' was not found.")
        self._agent.clear_error()
        return self._agent.status()

    def delete_ai_key(self) -> AIStatus:
        self._ai_key_store.delete_api_key()
        self._agent.clear_error()
        return self._agent.status()

    def test_ai_connection(self) -> ActionResultResponse:
        ok, msg = self._agent.test_connection()
        return ActionResultResponse(
            success=ok,
            message=msg,
            data={"ai": self.ai_status().model_dump()},
        )

    def list_ai_models(self) -> list[AIModelInfo]:
        return self._agent.list_models()

    def list_ai_confirmations(self) -> list[PendingConfirmation]:
        return self._ai_permissions.list_pending()

    def approve_ai_confirmation(self, confirmation_id: str) -> CommandResponse:
        return self._resolve_ai_confirmation(confirmation_id, approved=True)

    def reject_ai_confirmation(self, confirmation_id: str) -> CommandResponse:
        return self._resolve_ai_confirmation(confirmation_id, approved=False)

    def _resolve_ai_confirmation(self, confirmation_id: str, *, approved: bool) -> CommandResponse:
        result = self._agent.resolve_confirmation(confirmation_id, approved=approved)
        intent_name = result.intent or "ai_confirmation"
        item = ActivityItem(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.now(UTC).isoformat(),
            source="system",
            input_text="Approved AI action" if approved else "Cancelled AI action",
            response_text=result.message,
            intent=intent_name,
            success=result.success,
        )
        with self._lock:
            self._activity.appendleft(item)
        self._events.publish(
            VOICE_RESPONSE,
            {"message": result.message, "activity": item.model_dump()},
        )
        return CommandResponse(
            success=result.success,
            message=result.message,
            intent=intent_name,
            control=result.control,
            data=result.data,
        )

    def monitoring_status(self) -> MonitoringStatus:
        return self._activity_service.status()

    def grant_monitoring_consent(self) -> MonitoringStatus:
        updated = update_config_file({"monitoring": {"consent_granted": True, "enabled": True}})
        with self._lock:
            self._settings = updated
        self._activity_service.update_settings(updated.monitoring)
        self._sync_monitors_lifecycle()
        self._events.publish(
            SETTINGS_UPDATED,
            self.settings_view().model_dump(),
        )
        return self._activity_service.status()

    def pause_monitoring(self, *, minutes: int | None = None) -> MonitoringStatus:
        if minutes is None:
            updated = update_config_file({"monitoring": {"enabled": False}})
            with self._lock:
                self._settings = updated
            self._activity_service.update_settings(updated.monitoring)
        return self._activity_service.pause(minutes=minutes)

    def resume_monitoring(self) -> MonitoringStatus:
        updated = update_config_file({"monitoring": {"enabled": True}})
        with self._lock:
            self._settings = updated
        self._activity_service.update_settings(updated.monitoring)
        self._sync_monitors_lifecycle()
        return self._activity_service.resume()

    def activity_summary(self, target_date: Any = None) -> DailyActivitySummary:
        return self._activity_service.daily_summary(target_date)

    def list_activity_sessions(
        self,
        *,
        target_date: Any = None,
        kind: ActivityKind | None = None,
        category: ActivityCategory | None = None,
        limit: int = 500,
    ) -> list[ActivitySessionRecord]:
        return self._activity_service.list_sessions(
            target_date=target_date,
            kind=kind,
            category=category,
            limit=limit,
        )

    def log_manual_activity(self, req: ManualActivityRequest) -> ActivitySessionRecord:
        return self._activity_service.log_manual_activity(
            title=req.title,
            category=req.category,
            duration_minutes=req.duration_minutes,
            started_at=req.started_at,
            notes=req.notes,
        )

    def delete_activity_session(self, session_id: str) -> DeleteResponse:
        deleted = self._activity_service.delete_session(session_id)
        msg = "Activity entry deleted." if deleted else f"Activity entry '{session_id}' not found."
        return DeleteResponse(deleted=deleted, message=msg)

    def list_activity_rules(self) -> list[ActivityRuleRecord]:
        return self._activity_service.list_rules()

    def upsert_activity_rule(self, req: ActivityRuleUpsertRequest) -> ActivityRuleRecord:
        return self._activity_service.upsert_rule(
            kind=req.kind,
            pattern=req.pattern,
            category=req.category,
            reclassify_existing=req.reclassify_existing,
        )

    def delete_activity_rule(self, rule_id: str) -> DeleteResponse:
        deleted = self._activity_service.delete_rule(rule_id)
        msg = "Rule deleted." if deleted else f"Rule '{rule_id}' not found."
        return DeleteResponse(deleted=deleted, message=msg)

    def extension_registration_status(self) -> NativeHostRegistration:
        return get_registration_status()

    def register_browser_extension(
        self,
        req: RegisterExtensionRequest,
    ) -> NativeHostRegistration:
        reg = register_native_host(
            req.extension_id,
            register_chrome=req.register_chrome,
            register_edge=req.register_edge,
        )
        updated = update_config_file({"monitoring": {"browser_extension_id": reg.extension_id}})
        with self._lock:
            self._settings = updated
        self._activity_service.update_settings(updated.monitoring)
        self._events.publish(SETTINGS_UPDATED, self.settings_view().model_dump())
        return reg

    def purge_activity(self) -> PurgeActivityResponse:
        deleted = self._activity_service.purge_all()
        return PurgeActivityResponse(
            deleted_count=deleted,
            summary=self._activity_service.daily_summary(),
        )

    def shutdown(self) -> None:
        """Cleanly stop active voice threads, monitors, sync scheduler, and SQLite engine."""
        self._rollover_stop.set()
        if self._rollover_thread is not None and self._rollover_thread.is_alive():
            self._rollover_thread.join(timeout=2.0)
        self._rollover_thread = None
        if self._windows_monitor is not None:
            try:
                self._windows_monitor.stop()
            except Exception:
                logger.warning("Error stopping WindowsMonitor.", exc_info=True)
        if self._pipe_server is not None:
            try:
                self._pipe_server.stop()
            except Exception:
                logger.warning("Error stopping NamedPipeServer.", exc_info=True)
        self._activity_service.shutdown()
        self._sync_service.stop_scheduler()
        self.stop_voice()
        self._db.dispose()

    def request_shutdown(self) -> None:
        """Stop voice services and signal the hosting ASGI server to exit."""
        self.shutdown()
        if self._on_shutdown_requested is not None:
            self._on_shutdown_requested()
