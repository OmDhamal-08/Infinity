"""Unit tests for WakeWordDetector threshold, refractory window, and reset."""

from __future__ import annotations

import numpy as np
import pytest
from numpy.typing import NDArray

from infinity.voice.wake_word import WakeWordDetector

pytestmark = pytest.mark.unit


class _FakeWakeModel:
    def __init__(self, scores: list[float]) -> None:
        self._scores = scores
        self._idx = 0
        self.reset_count = 0

    def predict(self, x: NDArray[np.int16]) -> dict[str, float]:
        del x
        score = self._scores[self._idx]
        self._idx += 1
        return {"hey_infinity_v0.1": score}

    def reset(self) -> None:
        self.reset_count += 1


def test_wake_word_threshold_and_refractory_period() -> None:
    now = [10.0]
    model = _FakeWakeModel([0.2, 0.8, 0.9, 0.85])
    detector = WakeWordDetector(
        model=model,
        model_key="hey_infinity_v0.1",
        threshold=0.5,
        refractory_s=2.0,
        clock=lambda: now[0],
    )
    frame = np.zeros(1280, dtype=np.int16)

    assert detector.process(frame) is False
    assert detector.process(frame) is True
    assert model.reset_count == 1

    # Within refractory window (1.0s < 2.0s) -> suppressed
    now[0] = 11.0
    assert detector.process(frame) is False

    # Past refractory window (2.5s >= 2.0s) -> triggers again
    now[0] = 12.5
    assert detector.process(frame) is True
    assert model.reset_count == 2

    detector.reset()
    assert model.reset_count == 3
