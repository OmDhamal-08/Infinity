"""Unit tests for SpeechEndpointer frame-counted state transitions and preroll."""

from __future__ import annotations

import numpy as np
import pytest
from numpy.typing import NDArray

from infinity.voice.vad import EndpointEvent, SpeechEndpointer

pytestmark = pytest.mark.unit


class _SequenceVad:
    def __init__(self, probs: list[float]) -> None:
        self._probs = probs
        self._idx = 0
        self.reset_calls = 0

    def probability(self, frame: NDArray[np.int16]) -> float:
        del frame
        if self._idx < len(self._probs):
            val = self._probs[self._idx]
            self._idx += 1
            return val
        return 0.0

    def reset(self) -> None:
        self.reset_calls += 1


def _frame(value: int) -> NDArray[np.int16]:
    return np.full(1280, value, dtype=np.int16)


def test_endpointer_speech_ended_includes_preroll_and_trims_trailing_silence() -> None:
    # speech_start=200ms -> 3 frames, silence_end=240ms -> 3 frames, preroll=4, trailing=2
    vad = _SequenceVad([0.1, 0.1, 0.9, 0.9, 0.9, 0.8, 0.1, 0.1, 0.1])
    ep = SpeechEndpointer(
        vad,
        threshold=0.5,
        speech_start_ms=200,
        silence_end_ms=240,
        no_speech_timeout_s=2.0,
        max_utterance_s=10.0,
        preroll_frames=4,
        trailing_silence_frames=2,
    )

    events = [ep.push(_frame(i)) for i in range(9)]
    assert events[:-1] == [EndpointEvent.CONTINUE] * 8
    assert events[-1] == EndpointEvent.SPEECH_ENDED

    audio = ep.audio()
    # Preroll held frames 1..4 (4 frames) + speech frame 5 + 3 silence frames -> 1 trimmed -> 7
    assert audio.size == 7 * 1280
    assert audio[0] == 1
    assert audio[-1] == 7


def test_endpointer_seed_preroll_preserves_pre_wake_audio() -> None:
    vad = _SequenceVad([0.9, 0.9, 0.1, 0.1, 0.1, 0.1])
    ep = SpeechEndpointer(
        vad,
        threshold=0.45,
        speech_start_ms=160,
        silence_end_ms=320,  # 4 silence frames
        preroll_frames=6,
        trailing_silence_frames=1,
    )
    ep.seed_preroll([_frame(100), _frame(101)])

    events = [ep.push(_frame(i)) for i in range(6)]
    assert events[-1] == EndpointEvent.SPEECH_ENDED

    audio = ep.audio()
    # Seeded 100, 101 + speech 0, 1 + 1 kept trailing silence frame (frame 2) -> 5 frames
    assert audio.size == 5 * 1280
    assert audio[0] == 100
    assert audio[-1] == 2


def test_endpointer_no_speech_timeout() -> None:
    vad = _SequenceVad([0.1] * 10)
    ep = SpeechEndpointer(vad, no_speech_timeout_s=0.32, frame_ms=80)  # 4 frames

    events = [ep.push(_frame(i)) for i in range(4)]
    assert events == [
        EndpointEvent.CONTINUE,
        EndpointEvent.CONTINUE,
        EndpointEvent.CONTINUE,
        EndpointEvent.NO_SPEECH_TIMEOUT,
    ]
    assert ep.audio().size == 0


def test_endpointer_max_length_and_reset() -> None:
    vad = _SequenceVad([0.9] * 10)
    ep = SpeechEndpointer(
        vad,
        speech_start_ms=160,  # 2 frames
        silence_end_ms=700,
        max_utterance_s=0.40,  # 5 frames
        frame_ms=80,
        preroll_frames=2,
    )

    events = [ep.push(_frame(i)) for i in range(5)]
    assert events[-1] == EndpointEvent.MAX_LENGTH

    ep.reset()
    assert vad.reset_calls == 1
    assert ep.audio().size == 0
