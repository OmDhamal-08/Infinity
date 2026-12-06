"""Wake-word detection wrapper around openWakeWord ONNX models."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from infinity.config.settings import VoiceSettings
from infinity.voice.model_manager import ModelManager


class WakeWordModelProtocol(Protocol):
    """Minimal interface satisfied by openwakeword.Model and test fakes."""

    def predict(self, x: NDArray[np.int16]) -> Any: ...
    def reset(self) -> None: ...


class WakeWordDetector:
    """Applies threshold and refractory-period gating over a wake-word model."""

    def __init__(
        self,
        model: WakeWordModelProtocol,
        model_key: str,
        *,
        threshold: float = 0.5,
        refractory_s: float = 2.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._model = model
        self._model_key = model_key
        self._threshold = threshold
        self._refractory_s = refractory_s
        self._clock = clock
        self._last_trigger: float | None = None

    def process(self, frame: NDArray[np.int16]) -> bool:
        """Process one 80 ms int16 frame and return True when wake word fires."""
        raw = self._model.predict(frame)
        scores: dict[str, float] = raw[0] if isinstance(raw, tuple) else raw
        score = float(scores.get(self._model_key, 0.0))
        now = self._clock()

        if score < self._threshold:
            return False

        if self._last_trigger is not None and (now - self._last_trigger) < self._refractory_s:
            return False

        self._last_trigger = now
        self._model.reset()
        return True

    def reset(self) -> None:
        """Reset internal model buffers."""
        self._model.reset()


def create_wake_word_detector(
    settings: VoiceSettings,
    model_manager: ModelManager,
) -> WakeWordDetector:  # pragma: no cover
    """Build a WakeWordDetector backed by local openWakeWord ONNX files."""
    import openwakeword

    wake_path = model_manager.wake_word_path(settings.wake_word_model)
    melspec_path = model_manager.melspec_path()
    embedding_path = model_manager.embedding_path()

    oww_model = openwakeword.Model(
        wakeword_models=[str(wake_path)],
        inference_framework="onnx",
        melspec_model_path=str(melspec_path),
        embedding_model_path=str(embedding_path),
    )
    return WakeWordDetector(
        model=oww_model,
        model_key=wake_path.stem,
        threshold=settings.wake_word_threshold,
        refractory_s=settings.wake_word_refractory_s,
    )
