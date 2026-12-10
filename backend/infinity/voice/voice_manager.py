"""Voice pipeline state machine with self-trigger suppression and error recovery."""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable, Sequence
from enum import Enum
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from infinity.core.assistant import Assistant
from infinity.core.command_router import extract_wake_command, is_stray_wake_or_greeting
from infinity.core.events import VOICE_STATE_CHANGED, VOICE_WAKE_DETECTED, EventBus
from infinity.voice.microphone import MicrophoneError
from infinity.voice.speech_to_text import Transcription
from infinity.voice.text_to_speech import TextToSpeech
from infinity.voice.vad import EndpointEvent, SpeechEndpointer

logger = logging.getLogger("infinity.voice.voice_manager")


class VoiceState(Enum):
    """Lifecycle states of the voice assistant loop."""

    IDLE = "idle"
    CAPTURING = "capturing"
    TRANSCRIBING = "transcribing"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    PAUSED = "paused"
    STOPPED = "stopped"


class MicProtocol(Protocol):
    def start(self) -> None: ...
    def read(self, timeout: float = 0.25) -> NDArray[np.int16] | None: ...
    def clear(self) -> None: ...
    def stop(self) -> None: ...


class WakeDetectorProtocol(Protocol):
    def process(self, frame: NDArray[np.int16]) -> bool: ...
    def reset(self) -> None: ...


class SttProtocol(Protocol):
    def transcribe(self, audio_int16: NDArray[np.int16]) -> Transcription: ...


class VoiceManager:
    """Drives wake-word -> VAD capture -> STT -> Assistant -> TTS on a worker thread."""

    def __init__(
        self,
        *,
        mic: MicProtocol,
        wake: WakeDetectorProtocol | None,
        endpointer: SpeechEndpointer,
        stt: SttProtocol,
        tts: TextToSpeech,
        assistant: Assistant,
        events: EventBus,
        chime: Callable[[], None] | None = None,
        wake_preroll_frames: int = 6,
        use_wake_word: bool = True,
        wake_phrases: Sequence[str] = (
            "hey infinity",
            "ok infinity",
            "okay infinity",
            "hi infinity",
            "a infinity",
            "ay infinity",
            "eh infinity",
            "oh infinity",
            "infinity",
        ),
        on_transcription: Callable[[Transcription], None] | None = None,
        on_response: Callable[[str], None] | None = None,
    ) -> None:
        self._mic = mic
        self._wake = wake
        self._endpointer = endpointer
        self._stt = stt
        self._tts = tts
        self._assistant = assistant
        self._events = events
        self._chime = chime
        self._use_wake_word = use_wake_word
        self._wake_phrases = tuple(wake_phrases)
        self._on_transcription = on_transcription
        self._on_response = on_response

        self._idle_preroll: deque[NDArray[np.int16]] = deque(maxlen=max(0, wake_preroll_frames))
        self._manual_trigger = threading.Event()
        self._state = VoiceState.STOPPED
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def state(self) -> VoiceState:
        return self._state

    def _set_state(self, new_state: VoiceState) -> None:
        if self._state != new_state:
            prev = self._state
            self._state = new_state
            self._events.publish(
                VOICE_STATE_CHANGED,
                {"previous": prev.value, "state": new_state.value},
            )

    def start(self) -> None:
        """Start the microphone stream and background voice worker thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._set_state(VoiceState.IDLE)
        self._thread = threading.Thread(target=self._loop, name="infinity-voice", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Signal shutdown, stop TTS/mic, and join the worker thread."""
        self._stop_event.set()
        try:
            self._tts.stop()
        except Exception:
            logger.debug("TTS stop error during shutdown.", exc_info=True)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        self._thread = None
        try:
            self._mic.stop()
        except Exception:
            logger.debug("Mic stop error during shutdown.", exc_info=True)
        self._set_state(VoiceState.STOPPED)

    def pause(self) -> None:
        """Pause wake-word processing until resume() is called."""
        if self._state != VoiceState.STOPPED:
            self._set_state(VoiceState.PAUSED)

    def _reset_detectors(self) -> None:
        if self._wake is not None:
            self._wake.reset()
        self._endpointer.reset()
        self._idle_preroll.clear()

    def resume(self) -> None:
        """Resume wake-word listening after a pause."""
        if self._state == VoiceState.PAUSED:
            self._mic.clear()
            self._reset_detectors()
            self._set_state(VoiceState.IDLE)

    def trigger_listen(self) -> bool:
        """Manually trigger speech capture (used by Push-to-Talk mode)."""
        if self._state != VoiceState.IDLE:
            return False
        self._manual_trigger.set()
        return True

    def _enter_capturing(self, *, seed_preroll: bool) -> None:
        if self._chime is not None:
            self._chime()
        self._endpointer.reset()
        if seed_preroll and self._idle_preroll:
            self._endpointer.seed_preroll(list(self._idle_preroll))
        self._idle_preroll.clear()
        self._set_state(VoiceState.CAPTURING)

    def _speak_and_suppress(self, message: str) -> None:
        if self._on_response is not None:
            try:
                self._on_response(message)
            except Exception:
                logger.debug("Response callback failed.", exc_info=True)
        self._set_state(VoiceState.SPEAKING)
        try:
            self._tts.speak(message)
        finally:
            # Discard audio buffered while speaking so the assistant cannot wake itself.
            self._mic.clear()
            self._reset_detectors()

    def _transcribe_current(self) -> Transcription:
        self._set_state(VoiceState.TRANSCRIBING)
        transcription = self._stt.transcribe(self._endpointer.audio())
        self._endpointer.reset()
        logger.debug(
            "Transcription: text=%r logprob=%.2f no_speech=%.2f",
            transcription.text,
            transcription.avg_logprob,
            transcription.no_speech_prob,
        )
        if self._on_transcription is not None:
            try:
                self._on_transcription(transcription)
            except Exception:
                logger.debug("Transcription callback failed.", exc_info=True)
        return transcription

    def _execute_command_text(self, text: str) -> None:
        self._set_state(VoiceState.PROCESSING)
        result = self._assistant.handle_text(text)
        self._speak_and_suppress(result.message)

        if result.control == "pause":
            self._set_state(VoiceState.PAUSED)
        elif result.control == "shutdown":
            self._stop_event.set()
            self._set_state(VoiceState.STOPPED)
        else:
            self._set_state(VoiceState.IDLE)

    def _process_stt_wake_frame(self, frame: NDArray[np.int16]) -> None:
        event = self._endpointer.push(frame)
        if event == EndpointEvent.CONTINUE:
            return
        if event == EndpointEvent.NO_SPEECH_TIMEOUT:
            self._endpointer.reset()
            return

        transcription = self._transcribe_current()
        if transcription.is_low_confidence:
            self._set_state(VoiceState.IDLE)
            return

        matched, command = extract_wake_command(transcription.text, self._wake_phrases)
        if not matched:
            check_confirm = getattr(self._assistant, "is_pending_confirmation_reply", None)
            if callable(check_confirm) and check_confirm(transcription.text):
                self._execute_command_text(transcription.text)
                return
            self._set_state(VoiceState.IDLE)
            return

        self._events.publish(VOICE_WAKE_DETECTED, {})
        if command:
            self._execute_command_text(command)
        else:
            self._enter_capturing(seed_preroll=False)

    def run_once(self, frame: NDArray[np.int16]) -> None:
        """Process a single 80 ms frame through the voice state machine."""
        if self._state in (VoiceState.PAUSED, VoiceState.STOPPED):
            return

        try:
            if self._state == VoiceState.IDLE:
                if self._manual_trigger.is_set():
                    self._manual_trigger.clear()
                    self._mic.clear()
                    self._enter_capturing(seed_preroll=False)
                    return
                if not self._use_wake_word:
                    return
                if self._wake is None:
                    self._process_stt_wake_frame(frame)
                    return
                if self._idle_preroll.maxlen:
                    self._idle_preroll.append(frame)
                if self._wake.process(frame):
                    self._events.publish(VOICE_WAKE_DETECTED, {})
                    self._enter_capturing(seed_preroll=True)
                return

            if self._state == VoiceState.CAPTURING:
                event = self._endpointer.push(frame)
                if event == EndpointEvent.CONTINUE:
                    return
                if event == EndpointEvent.NO_SPEECH_TIMEOUT:
                    self._endpointer.reset()
                    self._set_state(VoiceState.IDLE)
                    return

                # SPEECH_ENDED or MAX_LENGTH
                transcription = self._transcribe_current()
                if transcription.is_low_confidence:
                    self._speak_and_suppress("Sorry, I didn't catch that.")
                    self._set_state(VoiceState.IDLE)
                    return

                if is_stray_wake_or_greeting(transcription.text, self._wake_phrases):
                    self._set_state(VoiceState.CAPTURING)
                    return

                self._execute_command_text(transcription.text)
        except Exception:
            logger.exception("Voice pipeline step failed; returning to IDLE.")
            self._mic.clear()
            self._reset_detectors()
            self._set_state(VoiceState.IDLE)

    def _loop(self) -> None:  # pragma: no cover
        backoff_s = 1.0
        while not self._stop_event.is_set():
            try:
                self._mic.start()
                backoff_s = 1.0
                while not self._stop_event.is_set():
                    frame = self._mic.read(timeout=0.25)
                    if frame is not None:
                        self.run_once(frame)
            except MicrophoneError as exc:
                logger.error("Microphone error: %s. Retrying in %.0fs.", exc, backoff_s)
                self._mic.stop()
                if self._stop_event.wait(backoff_s):
                    break
                backoff_s = min(backoff_s * 2.0, 30.0)
            except Exception:
                logger.exception("Unexpected voice worker error; restarting.")
                if self._stop_event.wait(1.0):
                    break
