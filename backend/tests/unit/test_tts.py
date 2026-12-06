"""Unit tests for FallbackTTS permanent failover behavior."""

from __future__ import annotations

import pytest

from infinity.voice.text_to_speech import FallbackTTS

pytestmark = pytest.mark.unit


class _RecordingTTS:
    def __init__(self, *, fail: bool = False) -> None:
        self._fail = fail
        self.spoken: list[str] = []
        self.stopped = 0

    def speak(self, text: str) -> None:
        if self._fail:
            raise RuntimeError("tts crashed")
        self.spoken.append(text)

    def stop(self) -> None:
        self.stopped += 1


def test_fallback_tts_switches_permanently_on_error() -> None:
    primary = _RecordingTTS(fail=True)
    fallback = _RecordingTTS(fail=False)
    tts = FallbackTTS(primary=primary, fallback=fallback)

    assert tts.using_fallback is False
    tts.speak("Hello")
    assert tts.using_fallback is True
    assert fallback.spoken == ["Hello"]

    tts.speak("Second")
    assert fallback.spoken == ["Hello", "Second"]

    tts.stop()
    assert fallback.stopped == 1
    assert primary.stopped == 0
