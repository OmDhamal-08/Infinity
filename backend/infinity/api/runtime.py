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
from infinity.api.schemas import (
    ActivityItem,
    AppInfo,
    AudioDeviceInfo,
    CommandResponse,
    DesktopSettingsView,
    HealthResponse,
    MicTestResponse,
    ModelDownloadResponse,
    ModelsStatusResponse,
    SettingsPatchRequest,
    SettingsResponse,
    StatusResponse,
    VoiceActionResponse,
    VoiceLifecycleStatus,
    VoiceSettingsView,
    VoiceStateResponse,
)
from infinity.automation.app_registry import AppRegistry, load_app_registry
from infinity.config.paths import resolve_config_file
from infinity.config.settings import Settings
from infinity.config.writer import update_config_file
from infinity.core.assistant import Assistant
from infinity.core.bootstrap import build_assistant, build_voice_manager
from infinity.core.events import (
    SETTINGS_UPDATED,
    VOICE_RESPONSE,
    VOICE_STATE_CHANGED,
    VOICE_TRANSCRIPTION,
    EventBus,
)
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
        on_shutdown_requested: Callable[[], None] | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._started_at = time.monotonic()
        self._settings = settings
        self._assistant, self._events = build_assistant(settings, events=events)
        self._app_registry: AppRegistry = load_app_registry(settings.resolved_apps_file)
        self._voice_factory = voice_factory or _default_voice_factory
        self._mic_test_runner = mic_test_runner or _default_mic_test_runner
        self._device_lister = device_lister or list_input_devices
        self._on_shutdown_requested = on_shutdown_requested

        self._voice_manager: ManagedVoiceProtocol | None = None
        self._stt: ManagedSttProtocol | None = None
        self._voice_status: VoiceLifecycleStatus = "standby"
        self._voice_error: str | None = None
        self._voice_loader_thread: threading.Thread | None = None
        self._voice_generation = 0
        self._activity: deque[ActivityItem] = deque(maxlen=100)
        self._last_voice_transcript: str | None = None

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
        if self.settings.desktop.auto_start_voice:
            logger.info("Auto-starting voice pipeline per desktop settings.")
            self.start_voice()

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
            "recent_activity": [item.model_dump() for item in list(self._activity)[:20]],
        }

    def list_apps(self) -> list[AppInfo]:
        with self._lock:
            entries = self._app_registry.entries()
        return [
            AppInfo(
                name=entry.name,
                aliases=list(entry.aliases),
                category=entry.category,
                launch_type=entry.launch_type,
                automation_allowed=entry.automation_allowed,
            )
            for entry in entries
        ]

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
            restart_required_for_voice=restart_required_for_voice,
        )

    def update_settings(self, patch: SettingsPatchRequest) -> SettingsResponse:
        raw_updates = patch.model_dump(exclude_unset=True)
        voice_changed = "voice" in raw_updates and bool(raw_updates["voice"])

        updated_settings = update_config_file(raw_updates)
        configure_logging(updated_settings)

        with self._lock:
            self._settings = updated_settings
            self._app_registry = load_app_registry(updated_settings.resolved_apps_file)
            voice_active = self._voice_status not in {"standby", "stopped", "error"}

        response = self.settings_view(restart_required_for_voice=voice_changed and voice_active)
        self._events.publish(SETTINGS_UPDATED, response.model_dump())
        return response

    def shutdown(self) -> None:
        """Cleanly stop active voice threads during server teardown."""
        self.stop_voice()

    def request_shutdown(self) -> None:
        """Stop voice services and signal the hosting ASGI server to exit."""
        self.shutdown()
        if self._on_shutdown_requested is not None:
            self._on_shutdown_requested()
