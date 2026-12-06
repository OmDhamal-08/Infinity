"""Audio constants and lightweight numpy resampling."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

SAMPLE_RATE = 16000
FRAME_SAMPLES = 1280  # 80 ms at 16 kHz, required by openWakeWord


def resample_int16(
    audio: NDArray[np.int16],
    src_rate: int,
    dst_rate: int = SAMPLE_RATE,
) -> NDArray[np.int16]:
    """Resample a 1-D int16 PCM array using linear interpolation (no scipy)."""
    if src_rate <= 0 or dst_rate <= 0:
        raise ValueError("Sample rates must be positive integers.")
    if src_rate == dst_rate or audio.size == 0:
        return audio.astype(np.int16, copy=False)

    dst_length = max(1, round(audio.size * dst_rate / src_rate))
    src_positions = np.linspace(0.0, float(audio.size - 1), num=dst_length, dtype=np.float64)
    src_indices = np.arange(audio.size, dtype=np.float64)
    resampled = np.interp(src_positions, src_indices, audio.astype(np.float64))
    return np.clip(np.rint(resampled), -32768, 32767).astype(np.int16)
