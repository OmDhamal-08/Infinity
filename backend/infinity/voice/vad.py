"""Voice Activity Detection (Silero ONNX) and deterministic frame-based speech endpointer."""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence
from enum import Enum
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray


class SpeechProbability(Protocol):
    """Computes speech probability in [0, 1] for a single 80 ms int16 frame."""

    def probability(self, frame: NDArray[np.int16]) -> float: ...
    def reset(self) -> None: ...


class SileroVad:  # pragma: no cover
    """Wrapper around openwakeword's ONNX Silero VAD implementation."""

    def __init__(self, model_path: Path, n_threads: int = 1) -> None:
        from openwakeword.vad import VAD

        self._vad = VAD(model_path=str(model_path), n_threads=n_threads)

    def probability(self, frame: NDArray[np.int16]) -> float:
        # 640 samples (40 ms) divides our 1280-sample (80 ms) frame evenly.
        return float(self._vad.predict(frame, frame_size=640))

    def reset(self) -> None:
        self._vad.reset_states()


class EndpointEvent(Enum):
    """State transitions returned by SpeechEndpointer.push()."""

    CONTINUE = "continue"
    SPEECH_ENDED = "speech_ended"
    NO_SPEECH_TIMEOUT = "no_speech_timeout"
    MAX_LENGTH = "max_length"


class SpeechEndpointer:
    """Frame-counted speech endpointing with preroll buffering and trailing-silence trimming."""

    def __init__(
        self,
        vad: SpeechProbability,
        *,
        threshold: float = 0.45,
        speech_start_ms: int = 160,
        silence_end_ms: int = 1000,
        no_speech_timeout_s: float = 5.0,
        max_utterance_s: float = 15.0,
        frame_ms: int = 80,
        preroll_frames: int = 6,
        trailing_silence_frames: int = 2,
    ) -> None:
        self._vad = vad
        self._threshold = threshold
        self._speech_start_frames = max(1, math.ceil(speech_start_ms / frame_ms))
        self._silence_end_frames = max(1, math.ceil(silence_end_ms / frame_ms))
        self._no_speech_frames = max(1, math.ceil((no_speech_timeout_s * 1000.0) / frame_ms))
        self._max_frames = max(1, math.ceil((max_utterance_s * 1000.0) / frame_ms))
        self._trailing_silence_frames = max(0, trailing_silence_frames)

        self._preroll: deque[NDArray[np.int16]] = deque(maxlen=max(1, preroll_frames))
        self._captured: list[NDArray[np.int16]] = []
        self._speech_started = False
        self._consecutive_speech = 0
        self._consecutive_silence = 0
        self._waiting_frames = 0

    def reset(self) -> None:
        """Clear buffers and reset VAD state for a new utterance."""
        self._vad.reset()
        self._preroll.clear()
        self._captured.clear()
        self._speech_started = False
        self._consecutive_speech = 0
        self._consecutive_silence = 0
        self._waiting_frames = 0

    def seed_preroll(self, frames: Sequence[NDArray[np.int16]]) -> None:
        """Preload recent pre-wake frames so one-breath commands are not clipped."""
        for frame in frames:
            self._preroll.append(frame)

    def push(self, frame: NDArray[np.int16]) -> EndpointEvent:
        """Consume one 80 ms frame and report whether capture should stop."""
        prob = self._vad.probability(frame)
        is_speech = prob >= self._threshold

        if not self._speech_started:
            self._preroll.append(frame)
            self._waiting_frames += 1

            if is_speech:
                self._consecutive_speech += 1
                if self._consecutive_speech >= self._speech_start_frames:
                    self._speech_started = True
                    self._captured.extend(self._preroll)
                    self._preroll.clear()
                    self._consecutive_silence = 0
            else:
                self._consecutive_speech = 0

            if not self._speech_started and self._waiting_frames >= self._no_speech_frames:
                return EndpointEvent.NO_SPEECH_TIMEOUT
            return EndpointEvent.CONTINUE

        self._captured.append(frame)
        if is_speech:
            self._consecutive_silence = 0
        else:
            self._consecutive_silence += 1
            if self._consecutive_silence >= self._silence_end_frames:
                return EndpointEvent.SPEECH_ENDED

        if len(self._captured) >= self._max_frames:
            return EndpointEvent.MAX_LENGTH

        return EndpointEvent.CONTINUE

    def audio(self) -> NDArray[np.int16]:
        """Return the captured utterance (with preroll and trimmed trailing silence)."""
        if not self._captured:
            return np.zeros(0, dtype=np.int16)
        excess_silence = max(0, self._consecutive_silence - self._trailing_silence_frames)
        if excess_silence > 0 and excess_silence < len(self._captured):
            frames = self._captured[:-excess_silence]
        else:
            frames = self._captured
        return np.concatenate(frames).astype(np.int16, copy=False)
