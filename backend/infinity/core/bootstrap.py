"""Composition root wiring settings, tools, assistant, and voice pipeline."""

from __future__ import annotations

import math
from collections.abc import Callable

from infinity.automation.app_controller import AppController
from infinity.automation.app_registry import load_app_registry
from infinity.config.settings import Settings
from infinity.core.assistant import Assistant
from infinity.core.command_router import CommandRouter
from infinity.core.events import EventBus
from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.app_tools import OpenApplicationTool
from infinity.core.tools.system_tools import GetDateTool, GetTimeTool
from infinity.voice.chime import play_chime
from infinity.voice.microphone import MicrophoneStream
from infinity.voice.model_manager import ModelManager
from infinity.voice.speech_to_text import SpeechToText, Transcription, build_initial_prompt
from infinity.voice.text_to_speech import create_tts
from infinity.voice.vad import SileroVad, SpeechEndpointer
from infinity.voice.voice_manager import VoiceManager
from infinity.voice.wake_word import create_wake_word_detector


def build_assistant(
    settings: Settings,
    events: EventBus | None = None,
) -> tuple[Assistant, EventBus]:
    """Build an Assistant with Phase 1 local tools and app registry."""
    bus = events if events is not None else EventBus()
    app_registry = load_app_registry(settings.resolved_apps_file)
    controller = AppController()

    tool_registry = ToolRegistry()
    tool_registry.register(GetTimeTool())
    tool_registry.register(GetDateTool())
    tool_registry.register(OpenApplicationTool(app_registry, controller))

    assistant = Assistant(CommandRouter(), tool_registry, bus)
    return assistant, bus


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
    app_registry = load_app_registry(settings.resolved_apps_file)
    prompt = build_initial_prompt(app_registry.names())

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
