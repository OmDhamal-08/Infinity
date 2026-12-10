"""Composition root wiring settings, DB, automation, sync, tools, and voice."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from infinity.ai.context_builder import ContextBuilder
from infinity.ai.credentials import GeminiKeyStore
from infinity.ai.gemini_client import GeminiProvider
from infinity.ai.orchestrator import AgentOrchestrator
from infinity.ai.permissions import PermissionManager
from infinity.automation.app_controller import AppController
from infinity.automation.app_store import AppStore
from infinity.automation.automation_store import AutomationStore
from infinity.automation.browser_controller import (
    BrowserController,
    BrowserProfile,
    discover_browser_profiles,
)
from infinity.automation.file_controller import FileController
from infinity.automation.target_resolver import TargetResolver
from infinity.automation.workflow_engine import WorkflowEngine, WorkflowStore
from infinity.config.settings import Settings
from infinity.core.assistant import Assistant
from infinity.core.command_router import CommandRouter
from infinity.core.events import EventBus
from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.app_tools import OpenApplicationTool
from infinity.core.tools.browser_tools import (
    OpenBrowserProfileTool,
    OpenGmailTool,
    OpenUrlTool,
)
from infinity.core.tools.file_tools import CreateFolderTool, OpenFileTool, OpenFolderTool
from infinity.core.tools.monitoring_tools import (
    GetActivitySummaryTool,
    LogManualActivityTool,
    PauseMonitoringTool,
    ResumeMonitoringTool,
)
from infinity.core.tools.system_tools import GetDateTool, GetTimeTool
from infinity.core.tools.task_tools import (
    CompleteTaskTool,
    CreateTaskTool,
    DeleteTaskTool,
    ListTasksTool,
)
from infinity.core.tools.workflow_tools import RunWorkflowTool
from infinity.database.engine import DatabaseManager
from infinity.database.task_repository import TaskRepository
from infinity.monitoring.activity_service import ActivityService
from infinity.monitoring.classifier import ActivityClassifier
from infinity.monitoring.native_installer import get_registration_status
from infinity.monitoring.repository import ActivityRepository
from infinity.productivity.task_service import TaskService
from infinity.sync.credentials import SecretStore
from infinity.sync.sync_service import ClientFactory, SyncService
from infinity.voice.chime import play_chime
from infinity.voice.microphone import MicrophoneStream
from infinity.voice.model_manager import ModelManager
from infinity.voice.speech_to_text import SpeechToText, Transcription, build_initial_prompt
from infinity.voice.text_to_speech import create_tts
from infinity.voice.vad import SileroVad, SpeechEndpointer
from infinity.voice.voice_manager import VoiceManager
from infinity.voice.wake_word import create_wake_word_detector


@dataclass(frozen=True)
class CoreComponents:
    """Bundled Phase 1-4 persistence, services, controllers, tool registry, and assistant."""

    assistant: Assistant
    events: EventBus
    tool_registry: ToolRegistry
    db: DatabaseManager
    task_repo: TaskRepository
    task_service: TaskService
    activity_repo: ActivityRepository
    activity_classifier: ActivityClassifier
    activity_service: ActivityService
    sync_service: SyncService
    app_store: AppStore
    app_controller: AppController
    automation_store: AutomationStore
    browser_controller: BrowserController
    file_controller: FileController
    workflow_store: WorkflowStore
    workflow_engine: WorkflowEngine
    ai_key_store: GeminiKeyStore
    ai_permissions: PermissionManager
    agent: AgentOrchestrator


def build_core_components(
    settings: Settings,
    events: EventBus | None = None,
    *,
    app_controller: AppController | None = None,
    browser_controller: BrowserController | None = None,
    file_controller: FileController | None = None,
    profile_discoverer: Callable[[], list[BrowserProfile]] = discover_browser_profiles,
    secret_store: SecretStore | None = None,
    sync_client_factory: ClientFactory | None = None,
    ai_secret_store: SecretStore | None = None,
    gemini_provider: GeminiProvider | None = None,
) -> CoreComponents:
    """Wire all local stores, SQLite DB, SyncService, tools, TargetResolver, and Assistant."""
    bus = events if events is not None else EventBus()
    db = DatabaseManager(settings.resolved_db_file)
    task_repo = TaskRepository(db)

    sync_holder: list[SyncService] = []
    task_service = TaskService(
        task_repo,
        bus,
        should_enqueue_sync=lambda: bool(sync_holder and sync_holder[0].is_enabled()),
    )
    sync_service = SyncService(
        settings,
        task_repo,
        task_service,
        bus,
        secret_store=secret_store,
        client_factory=sync_client_factory,
    )
    sync_holder.append(sync_service)

    app_store = AppStore(settings.resolved_apps_file)
    automation_store = AutomationStore(settings.resolved_automation_file)
    workflow_store = WorkflowStore(settings.resolved_workflows_file)

    activity_repo = ActivityRepository(db)
    activity_classifier = ActivityClassifier(app_store, activity_repo)
    activity_service = ActivityService(
        settings.monitoring,
        activity_repo,
        activity_classifier,
        bus,
        native_host_checker=lambda: get_registration_status().registered,
    )

    apps_ctrl = app_controller if app_controller is not None else AppController()
    browser_ctrl = browser_controller if browser_controller is not None else BrowserController()
    file_ctrl = file_controller if file_controller is not None else FileController()

    tool_registry = ToolRegistry()
    workflow_engine = WorkflowEngine(tool_registry, bus)

    tool_registry.register(GetTimeTool())
    tool_registry.register(GetDateTool())
    tool_registry.register(OpenApplicationTool(app_store, apps_ctrl))
    tool_registry.register(OpenBrowserProfileTool(browser_ctrl))
    tool_registry.register(OpenUrlTool(browser_ctrl, automation_store))
    tool_registry.register(
        OpenGmailTool(browser_ctrl, automation_store, profile_discoverer=profile_discoverer)
    )
    tool_registry.register(OpenFolderTool(file_ctrl, automation_store))
    tool_registry.register(OpenFileTool(file_ctrl))
    tool_registry.register(CreateFolderTool(file_ctrl))
    tool_registry.register(RunWorkflowTool(workflow_store, workflow_engine))
    tool_registry.register(CreateTaskTool(task_service))
    tool_registry.register(ListTasksTool(task_service))
    tool_registry.register(CompleteTaskTool(task_service))
    tool_registry.register(DeleteTaskTool(task_service))
    tool_registry.register(LogManualActivityTool(activity_service))
    tool_registry.register(GetActivitySummaryTool(activity_service))
    tool_registry.register(PauseMonitoringTool(activity_service))
    tool_registry.register(ResumeMonitoringTool(activity_service))

    resolver = TargetResolver(
        app_store=app_store,
        automation_store=automation_store,
        workflow_store=workflow_store,
        profile_discoverer=profile_discoverer,
    )
    ai_key_store = GeminiKeyStore(store=ai_secret_store)
    ai_permissions = PermissionManager(
        tool_registry,
        confirmation_mode=settings.ai.confirmation_mode,
    )
    context_builder = ContextBuilder(
        app_store=app_store,
        automation_store=automation_store,
        workflow_store=workflow_store,
        task_service=task_service,
        activity_service=activity_service,
        profile_discoverer=profile_discoverer,
    )
    agent = AgentOrchestrator(
        settings=settings.ai,
        registry=tool_registry,
        events=bus,
        context_builder=context_builder,
        key_store=ai_key_store,
        permissions=ai_permissions,
        provider=gemini_provider,
    )
    assistant = Assistant(CommandRouter(), tool_registry, bus, resolver=resolver, agent=agent)
    return CoreComponents(
        assistant=assistant,
        events=bus,
        tool_registry=tool_registry,
        db=db,
        task_repo=task_repo,
        task_service=task_service,
        activity_repo=activity_repo,
        activity_classifier=activity_classifier,
        activity_service=activity_service,
        sync_service=sync_service,
        app_store=app_store,
        app_controller=apps_ctrl,
        automation_store=automation_store,
        browser_controller=browser_ctrl,
        file_controller=file_ctrl,
        workflow_store=workflow_store,
        workflow_engine=workflow_engine,
        ai_key_store=ai_key_store,
        ai_permissions=ai_permissions,
        agent=agent,
    )


def build_assistant(
    settings: Settings,
    events: EventBus | None = None,
) -> tuple[Assistant, EventBus]:
    """Build an Assistant wired with all local Phase 1-4 tools."""
    components = build_core_components(settings, events=events)
    return components.assistant, components.events


def build_voice_manager(
    settings: Settings,
    assistant: Assistant,
    events: EventBus,
    *,
    use_wake_word: bool = True,
    on_transcription: Callable[[Transcription], None] | None = None,
    on_response: Callable[[str], None] | None = None,
) -> tuple[VoiceManager, SpeechToText]:  # pragma: no cover
    """Build a VoiceManager wired to real local audio and ML models."""
    model_manager = ModelManager(settings.resolved_model_dir)
    app_store = AppStore(settings.resolved_apps_file)
    automation_store = AutomationStore(settings.resolved_automation_file)
    workflow_store = WorkflowStore(settings.resolved_workflows_file)
    profile_names = [prof.display_name for prof in discover_browser_profiles()]
    vocab = sorted(
        set(
            app_store.names()
            + workflow_store.names()
            + automation_store.vocabulary_names()
            + profile_names
        )
    )
    prompt = build_initial_prompt(vocab)

    mic = MicrophoneStream(device=settings.voice.input_device)
    wake = (
        create_wake_word_detector(settings.voice, model_manager)
        if use_wake_word and settings.voice.wake_word_engine == "openwakeword"
        else None
    )
    vad = SileroVad(model_manager.vad_path())

    preroll_frames = max(4, math.ceil(settings.voice.wake_preroll_ms / 80))
    endpointer = SpeechEndpointer(
        vad=vad,
        threshold=settings.voice.vad_threshold,
        speech_start_ms=settings.voice.speech_start_ms,
        silence_end_ms=settings.voice.silence_end_ms,
        no_speech_timeout_s=settings.voice.no_speech_timeout_s,
        max_utterance_s=settings.voice.max_utterance_s,
        preroll_frames=preroll_frames,
    )
    stt = SpeechToText(
        settings.voice,
        settings.resolved_model_dir,
        initial_prompt=prompt,
    )
    tts = create_tts(settings.voice, model_manager)

    manager = VoiceManager(
        mic=mic,
        wake=wake,
        endpointer=endpointer,
        stt=stt,
        tts=tts,
        assistant=assistant,
        events=events,
        chime=play_chime if settings.voice.wake_chime_enabled else None,
        wake_preroll_frames=preroll_frames,
        use_wake_word=use_wake_word,
        wake_phrases=settings.voice.wake_phrases,
        on_transcription=on_transcription,
        on_response=on_response,
    )
    return manager, stt
