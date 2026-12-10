"""Pydantic v2 request and response schemas for the local Infinity API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from infinity.ai.schemas import AIKeyView, AIModelInfo, AIStatus, PendingConfirmation
from infinity.automation.app_discovery import DiscoveredApp
from infinity.automation.automation_store import FolderBookmark, GmailShortcut, WebsiteBookmark
from infinity.automation.browser_controller import BrowserKind, BrowserProfile
from infinity.automation.workflow_engine import (
    WorkflowDefinition,
    WorkflowRunResult,
    WorkflowStep,
)
from infinity.database.data_transfer import LocalDataExport
from infinity.database.task_repository import (
    TaskCategory,
    TaskPriority,
    TaskRecord,
    TaskRecurrence,
    TaskStatus,
)
from infinity.monitoring.activity_service import (
    DailyActivitySummary,
    MonitoringStatus,
)
from infinity.monitoring.native_installer import NativeHostRegistration
from infinity.monitoring.repository import (
    ActivityCategory,
    ActivityKind,
    ActivityRuleRecord,
    ActivitySessionRecord,
    RuleKind,
)
from infinity.productivity.task_service import TaskSummary
from infinity.sync.sync_service import SyncStatus

VoiceLifecycleStatus = Literal[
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
]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    app: str
    version: str
    voice_state: VoiceLifecycleStatus


class VoiceStateResponse(BaseModel):
    state: VoiceLifecycleStatus
    running: bool
    stt_model: str
    stt_device: str
    stt_compute_type: str
    tts_engine: str
    wake_word_engine: Literal["stt", "openwakeword"]
    error: str | None = None


class VoiceActionResponse(BaseModel):
    accepted: bool
    message: str
    voice: VoiceStateResponse


class ActivityItem(BaseModel):
    id: str
    timestamp: str
    source: Literal["voice", "text", "system"]
    input_text: str | None = None
    response_text: str
    intent: str
    success: bool


class StatusResponse(BaseModel):
    app: str
    version: str
    environment: Literal["development", "production"]
    uptime_s: float
    config_file: str
    apps_file: str
    data_dir: str
    log_dir: str
    model_dir: str
    voice: VoiceStateResponse
    models: dict[str, bool]
    recent_activity: list[ActivityItem]


class CommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    speak: bool = False


class CommandResponse(BaseModel):
    success: bool
    message: str
    intent: str
    control: Literal["pause", "shutdown"] | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class AppInfo(BaseModel):
    name: str
    aliases: list[str]
    category: Literal["productive", "learning", "entertainment", "neutral", "unknown"]
    launch_type: Literal["exe", "aumid", "uri"]
    target: str = ""
    args: list[str] = Field(default_factory=list)
    automation_allowed: bool
    verify: Literal["process", "none"] = "process"
    source: Literal["default", "user"] = "default"
    is_override: bool = False


class AppUpsertRequest(BaseModel):
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    category: Literal["productive", "learning", "entertainment", "neutral", "unknown"] = "unknown"
    launch_type: Literal["exe", "aumid", "uri"] = "exe"
    target: str = Field(min_length=1)
    args: list[str] = Field(default_factory=list)
    automation_allowed: bool = True
    verify: Literal["process", "none"] = "process"


class DeleteResponse(BaseModel):
    deleted: bool
    message: str


class ActionResultResponse(BaseModel):
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class ShortcutsResponse(BaseModel):
    gmail_shortcuts: list[GmailShortcut]
    website_bookmarks: list[WebsiteBookmark] = Field(default_factory=list)
    folder_bookmarks: list[FolderBookmark]


class GmailShortcutUpsertRequest(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    account_index: int = Field(default=0, ge=0, le=20)


class WebsiteBookmarkUpsertRequest(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    url: str = Field(min_length=1)
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None


class OpenBrowserProfileRequest(BaseModel):
    browser: BrowserKind = "chrome"
    profile_directory: str | None = None
    open_gmail: bool = False
    account_index: int = Field(default=0, ge=0, le=20)


class FolderBookmarkUpsertRequest(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    path: str = Field(min_length=1)


class WorkflowUpsertRequest(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    stop_on_error: bool = True
    steps: list[WorkflowStep] = Field(min_length=1, max_length=30)


class PlacementTemplateRequest(BaseModel):
    profile_directory: str | None = "Default"
    gmail_account_index: int = Field(default=0, ge=0, le=20)
    workspace_folder: str = "Documents"


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    status: TaskStatus = "todo"
    priority: TaskPriority = "medium"
    category: TaskCategory = "other"
    recurrence: TaskRecurrence = "none"
    due_at: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    category: TaskCategory | None = None
    recurrence: TaskRecurrence | None = None
    due_at: datetime | None = None
    clear_due_at: bool = False
    estimated_minutes: int | None = Field(default=None, ge=1, le=1440)
    clear_estimated_minutes: bool = False


class TasksResponse(BaseModel):
    tasks: list[TaskRecord]
    summary: TaskSummary


class SyncLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=512)


class PurgeDataRequest(BaseModel):
    confirm: bool = False


class PurgeDataResponse(BaseModel):
    deleted_count: int
    summary: TaskSummary


class GeminiKeyRequest(BaseModel):
    api_key: str = Field(min_length=10, max_length=256)
    label: str = Field(default="", max_length=60)


class MonitoringPauseRequest(BaseModel):
    minutes: int | None = Field(default=None, ge=1, le=720)


class ManualActivityRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: ActivityCategory = "neutral"
    duration_minutes: int = Field(ge=1, le=1440)
    started_at: datetime | None = None
    notes: str = Field(default="", max_length=1000)


class ActivityRuleUpsertRequest(BaseModel):
    kind: RuleKind
    pattern: str = Field(min_length=1, max_length=240)
    category: ActivityCategory
    reclassify_existing: bool = True


class RegisterExtensionRequest(BaseModel):
    extension_id: str = Field(min_length=32, max_length=64)
    register_chrome: bool = True
    register_edge: bool = True


class PurgeActivityResponse(BaseModel):
    deleted_count: int
    summary: DailyActivitySummary


__all__ = [
    "AIKeyView",
    "AIModelInfo",
    "AISettingsPatch",
    "AISettingsView",
    "AIStatus",
    "ActionResultResponse",
    "ActivityCategory",
    "ActivityItem",
    "ActivityKind",
    "ActivityRuleRecord",
    "ActivityRuleUpsertRequest",
    "ActivitySessionRecord",
    "AppInfo",
    "AppUpsertRequest",
    "AudioDeviceInfo",
    "BrowserProfile",
    "CommandRequest",
    "CommandResponse",
    "DailyActivitySummary",
    "DeleteResponse",
    "DesktopSettingsPatch",
    "DesktopSettingsView",
    "DiscoveredApp",
    "FolderBookmark",
    "FolderBookmarkUpsertRequest",
    "GeminiKeyRequest",
    "GmailShortcut",
    "GmailShortcutUpsertRequest",
    "HealthResponse",
    "LocalDataExport",
    "ManualActivityRequest",
    "MicTestRequest",
    "MicTestResponse",
    "ModelDownloadResponse",
    "ModelsStatusResponse",
    "MonitoringPauseRequest",
    "MonitoringSettingsPatch",
    "MonitoringSettingsView",
    "MonitoringStatus",
    "NativeHostRegistration",
    "OpenBrowserProfileRequest",
    "PendingConfirmation",
    "PlacementTemplateRequest",
    "PurgeActivityResponse",
    "PurgeDataRequest",
    "PurgeDataResponse",
    "RegisterExtensionRequest",
    "RuleKind",
    "SettingsPatchRequest",
    "SettingsResponse",
    "ShortcutsResponse",
    "ShutdownResponse",
    "StatusResponse",
    "SyncLoginRequest",
    "SyncSettingsPatch",
    "SyncSettingsView",
    "SyncStatus",
    "TaskCreateRequest",
    "TaskRecord",
    "TaskSummary",
    "TaskUpdateRequest",
    "TasksResponse",
    "VoiceActionResponse",
    "VoiceLifecycleStatus",
    "VoiceSettingsPatch",
    "VoiceSettingsView",
    "VoiceStateResponse",
    "WebsiteBookmark",
    "WebsiteBookmarkUpsertRequest",
    "WorkflowDefinition",
    "WorkflowRunResult",
    "WorkflowUpsertRequest",
]


class AudioDeviceInfo(BaseModel):
    index: int
    name: str
    max_input_channels: int
    default_samplerate: float
    host_api: str
    is_default: bool


class MicTestRequest(BaseModel):
    device: int | str | None = None
    seconds: float = Field(default=3.0, ge=1.0, le=10.0)


class MicTestResponse(BaseModel):
    capture_rate: int
    frames_captured: int
    rms: float
    rms_dbfs: float
    peak: float
    peak_dbfs: float
    max_vad_prob: float
    speech_frames: int
    total_frames: int
    vad_threshold: float
    transcript: str
    avg_logprob: float
    no_speech_prob: float
    is_low_confidence: bool
    stt_model: str
    stt_device: str
    warning: str | None = None


class ModelsStatusResponse(BaseModel):
    model_dir: str
    models: dict[str, bool]
    all_ready: bool


class ModelDownloadResponse(BaseModel):
    model_dir: str
    models: dict[str, bool]
    all_ready: bool
    message: str


class VoiceSettingsView(BaseModel):
    input_device: int | str | None
    wake_word_engine: Literal["stt", "openwakeword"]
    wake_word_model: str
    wake_phrases: list[str]
    wake_word_threshold: float
    wake_chime_enabled: bool
    vad_threshold: float
    speech_start_ms: int
    silence_end_ms: int
    no_speech_timeout_s: float
    max_utterance_s: float
    stt_model: str
    stt_device: Literal["auto", "cpu", "cuda"]
    stt_compute_type: str
    stt_language: str
    audio_normalize: bool
    tts_engine: Literal["piper", "sapi"]
    piper_voice: str


class DesktopSettingsView(BaseModel):
    theme: Literal["dark", "light", "system"]
    auto_start_voice: bool
    minimize_to_tray: bool
    notifications_enabled: bool


class SyncSettingsView(BaseModel):
    enabled: bool
    supabase_url: str
    supabase_anon_key: str
    auto_sync_interval_s: int


class AISettingsView(BaseModel):
    enabled: bool
    model: str
    confirmation_mode: Literal["destructive", "all"]
    max_plan_steps: int
    timeout_s: float
    temperature: float
    privacy_notice_acknowledged: bool


class MonitoringSettingsView(BaseModel):
    consent_granted: bool
    enabled: bool
    track_window_titles: bool
    idle_threshold_s: int
    min_session_s: int
    browser_extension_enabled: bool
    browser_extension_id: str
    retention_days: int


class SettingsResponse(BaseModel):
    environment: Literal["development", "production"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    voice: VoiceSettingsView
    desktop: DesktopSettingsView
    sync: SyncSettingsView
    ai: AISettingsView
    monitoring: MonitoringSettingsView
    restart_required_for_voice: bool = False


class VoiceSettingsPatch(BaseModel):
    input_device: int | str | None = None
    wake_word_engine: Literal["stt", "openwakeword"] | None = None
    wake_word_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    wake_chime_enabled: bool | None = None
    vad_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    speech_start_ms: int | None = Field(default=None, ge=80, le=2000)
    silence_end_ms: int | None = Field(default=None, ge=160, le=5000)
    no_speech_timeout_s: float | None = Field(default=None, ge=1.0, le=30.0)
    max_utterance_s: float | None = Field(default=None, ge=2.0, le=60.0)
    stt_model: str | None = None
    stt_device: Literal["auto", "cpu", "cuda"] | None = None
    audio_normalize: bool | None = None
    tts_engine: Literal["piper", "sapi"] | None = None
    piper_voice: str | None = None


class DesktopSettingsPatch(BaseModel):
    theme: Literal["dark", "light", "system"] | None = None
    auto_start_voice: bool | None = None
    minimize_to_tray: bool | None = None
    notifications_enabled: bool | None = None


class SyncSettingsPatch(BaseModel):
    enabled: bool | None = None
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    auto_sync_interval_s: int | None = Field(default=None, ge=15, le=3600)


class AISettingsPatch(BaseModel):
    enabled: bool | None = None
    model: str | None = Field(default=None, min_length=3, max_length=100)
    confirmation_mode: Literal["destructive", "all"] | None = None
    max_plan_steps: int | None = Field(default=None, ge=1, le=12)
    timeout_s: float | None = Field(default=None, ge=5.0, le=120.0)
    temperature: float | None = Field(default=None, ge=0.0, le=1.0)
    privacy_notice_acknowledged: bool | None = None


class MonitoringSettingsPatch(BaseModel):
    consent_granted: bool | None = None
    enabled: bool | None = None
    track_window_titles: bool | None = None
    idle_threshold_s: int | None = Field(default=None, ge=30, le=3600)
    min_session_s: int | None = Field(default=None, ge=0, le=30)
    browser_extension_enabled: bool | None = None
    browser_extension_id: str | None = Field(default=None, max_length=64)
    retention_days: int | None = Field(default=None, ge=7, le=3650)


class SettingsPatchRequest(BaseModel):
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] | None = None
    voice: VoiceSettingsPatch | None = None
    desktop: DesktopSettingsPatch | None = None
    sync: SyncSettingsPatch | None = None
    ai: AISettingsPatch | None = None
    monitoring: MonitoringSettingsPatch | None = None


class ShutdownResponse(BaseModel):
    status: Literal["shutting_down"] = "shutting_down"
