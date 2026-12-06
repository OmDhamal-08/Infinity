"""Short non-blocking wake-word acknowledgement chime."""

from __future__ import annotations

import logging

import numpy as np

from infinity.voice.audio import SAMPLE_RATE

logger = logging.getLogger("infinity.voice.chime")


def play_chime(frequency_hz: float = 880.0, duration_ms: int = 120) -> None:  # pragma: no cover
    """Play a brief, gentle sine tone (shorter than speech_start_ms so VAD ignores it)."""
    try:
        import sounddevice as sd

        num_samples = int(SAMPLE_RATE * duration_ms / 1000)
        t = np.linspace(0.0, duration_ms / 1000.0, num_samples, endpoint=False, dtype=np.float32)
        envelope = np.hanning(num_samples).astype(np.float32)
        tone = 0.15 * np.sin(2.0 * np.pi * frequency_hz * t) * envelope
        sd.play(tone, samplerate=SAMPLE_RATE, blocking=False)
    except Exception:
        logger.debug("Chime playback skipped.", exc_info=True)
