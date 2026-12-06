"""Unit tests for numpy int16 resampling."""

from __future__ import annotations

import numpy as np
import pytest

from infinity.voice.audio import FRAME_SAMPLES, resample_int16
from infinity.voice.microphone import MicrophoneStream, measure_audio_levels

pytestmark = pytest.mark.unit


def test_resample_int16_passthrough_and_downsample() -> None:
    empty = np.zeros(0, dtype=np.int16)
    assert resample_int16(empty, 22050, 16000).size == 0

    src = np.linspace(-10000, 10000, 22050, dtype=np.int16)
    same = resample_int16(src, 16000, 16000)
    assert np.array_equal(same, src)

    down = resample_int16(src, 22050, 16000)
    assert down.dtype == np.int16
    assert down.size == 16000

    with pytest.raises(ValueError, match="positive"):
        resample_int16(src, 0, 16000)


def test_microphone_native_rate_resampling_and_audio_levels() -> None:
    mic = MicrophoneStream()
    mic._capture_rate = 48000
    # 3840 samples at 48 kHz -> 1280 samples (1 exact frame) at 16 kHz
    mic._ingest_samples(np.full(3840, 16384, dtype=np.int16))
    frame = mic.read(timeout=0.05)
    assert frame is not None
    assert frame.size == FRAME_SAMPLES

    stats = measure_audio_levels(frame)
    assert stats.peak == pytest.approx(0.5, rel=1e-2)
    assert stats.rms == pytest.approx(0.5, rel=1e-2)
    assert stats.peak_dbfs == pytest.approx(-6.02, abs=0.2)

    silent = measure_audio_levels(np.zeros(0, dtype=np.int16))
    assert silent.rms == 0.0
    assert silent.rms_dbfs == -120.0
