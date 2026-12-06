"""Microphone capture stream backed by sounddevice (16 kHz mono int16, 80 ms frames)."""

from __future__ import annotations

import contextlib
import logging
import math
import queue
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from infinity.voice.audio import FRAME_SAMPLES, SAMPLE_RATE, resample_int16

logger = logging.getLogger("infinity.voice.microphone")


class MicrophoneError(RuntimeError):
    """Raised when the microphone cannot be opened or read."""


@dataclass(frozen=True)
class AudioInputDevice:
    """Summary of an available audio input device."""

    index: int
    name: str
    max_input_channels: int
    default_samplerate: float
    host_api: str = ""
    is_default: bool = False


@dataclass(frozen=True)
class AudioLevelStats:
    """Summary amplitude metrics for a captured int16 audio buffer."""

    rms: float
    peak: float
    rms_dbfs: float
    peak_dbfs: float


def measure_audio_levels(audio_int16: NDArray[np.int16]) -> AudioLevelStats:
    """Compute normalized RMS/peak amplitude and dBFS for a 1-D int16 buffer."""
    if audio_int16.size == 0:
        return AudioLevelStats(rms=0.0, peak=0.0, rms_dbfs=-120.0, peak_dbfs=-120.0)
    audio_f = audio_int16.astype(np.float32) / 32768.0
    rms = float(np.sqrt(np.mean(audio_f * audio_f)))
    peak = float(np.max(np.abs(audio_f)))
    rms_dbfs = 20.0 * math.log10(rms) if rms > 1e-6 else -120.0
    peak_dbfs = 20.0 * math.log10(peak) if peak > 1e-6 else -120.0
    return AudioLevelStats(rms=rms, peak=peak, rms_dbfs=rms_dbfs, peak_dbfs=peak_dbfs)


def list_input_devices() -> list[AudioInputDevice]:  # pragma: no cover
    """Return all available audio input devices with host API and default marker."""
    import sounddevice as sd

    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        default_input = sd.default.device[0]
    except Exception as exc:
        raise MicrophoneError(f"Could not query audio devices: {exc}") from exc

    result: list[AudioInputDevice] = []
    for idx, dev in enumerate(devices):
        max_in = int(dev.get("max_input_channels", 0))
        if max_in > 0:
            hostapi_idx = int(dev.get("hostapi", -1))
            host_name = (
                str(hostapis[hostapi_idx].get("name", ""))
                if 0 <= hostapi_idx < len(hostapis)
                else ""
            )
            result.append(
                AudioInputDevice(
                    index=idx,
                    name=str(dev.get("name", f"Device {idx}")),
                    max_input_channels=max_in,
                    default_samplerate=float(dev.get("default_samplerate", 0.0)),
                    host_api=host_name,
                    is_default=(idx == default_input),
                )
            )
    return result


class MicrophoneStream:
    """Continuous 16 kHz mono int16 frame producer with bounded drop-oldest queue.

    Falls back to the device's native sample rate and resamples to 16 kHz when a
    Windows host API (such as WASAPI at 48 kHz) rejects direct 16 kHz capture.
    """

    def __init__(
        self,
        device: int | str | None = None,
        max_queue_frames: int = 50,
    ) -> None:
        self._device = device
        self._queue: queue.Queue[NDArray[np.int16]] = queue.Queue(maxsize=max_queue_frames)
        self._stream: Any = None
        self._capture_rate: int = SAMPLE_RATE
        self._residual: NDArray[np.int16] = np.zeros(0, dtype=np.int16)

    @property
    def capture_rate(self) -> int:
        """Sample rate currently opened on the underlying input device."""
        return self._capture_rate

    def _enqueue_frame(self, frame: NDArray[np.int16]) -> None:
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            with contextlib.suppress(queue.Empty):
                self._queue.get_nowait()
            with contextlib.suppress(queue.Full):
                self._queue.put_nowait(frame)

    def _ingest_samples(self, mono_samples: NDArray[np.int16]) -> None:
        """Resample (if needed) and slice incoming mono samples into exact 80 ms frames."""
        samples = (
            resample_int16(mono_samples, self._capture_rate, SAMPLE_RATE)
            if self._capture_rate != SAMPLE_RATE
            else mono_samples
        )
        if self._residual.size > 0:
            samples = np.concatenate((self._residual, samples))
            self._residual = np.zeros(0, dtype=np.int16)

        offset = 0
        total = samples.size
        while offset + FRAME_SAMPLES <= total:
            chunk = np.array(samples[offset : offset + FRAME_SAMPLES], dtype=np.int16, copy=True)
            self._enqueue_frame(chunk)
            offset += FRAME_SAMPLES
        if offset < total:
            self._residual = np.array(samples[offset:], dtype=np.int16, copy=True)

    def _callback(
        self,
        indata: NDArray[np.int16],
        frames: int,
        time_info: Any,
        status: Any,
    ) -> None:  # pragma: no cover
        del frames, time_info, status
        mono = np.array(indata[:, 0], dtype=np.int16, copy=True)
        self._ingest_samples(mono)

    def start(self) -> None:  # pragma: no cover
        """Open and start the sounddevice InputStream (with native-rate fallback)."""
        import sounddevice as sd

        if self._stream is not None:
            return
        self._residual = np.zeros(0, dtype=np.int16)
        try:
            self._capture_rate = SAMPLE_RATE
            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=FRAME_SAMPLES,
                device=self._device,
                callback=self._callback,
            )
            self._stream.start()
            return
        except Exception as direct_exc:
            self._stream = None
            logger.debug(
                "Direct 16 kHz capture failed for device=%r (%s); trying native sample rate.",
                self._device,
                direct_exc,
            )

        try:
            dev_info = sd.query_devices(self._device, kind="input")
            native_rate = round(float(dev_info.get("default_samplerate", SAMPLE_RATE)))
            if native_rate <= 0 or native_rate == SAMPLE_RATE:
                raise MicrophoneError(
                    f"Unable to open microphone (device={self._device!r}) at 16000 Hz."
                )
            native_block = max(1, round(native_rate * FRAME_SAMPLES / SAMPLE_RATE))
            self._capture_rate = native_rate
            self._stream = sd.InputStream(
                samplerate=native_rate,
                channels=1,
                dtype="int16",
                blocksize=native_block,
                device=self._device,
                callback=self._callback,
            )
            self._stream.start()
            logger.info(
                "Opened microphone (device=%r) at native %d Hz; resampling to %d Hz.",
                self._device,
                native_rate,
                SAMPLE_RATE,
            )
        except MicrophoneError:
            self._stream = None
            raise
        except Exception as exc:
            self._stream = None
            raise MicrophoneError(
                f"Unable to open microphone (device={self._device!r}): {exc}"
            ) from exc

    def read(self, timeout: float = 0.25) -> NDArray[np.int16] | None:
        """Read the next 80 ms frame, or None on timeout."""
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def clear(self) -> None:
        """Drop all queued frames (used after TTS playback to prevent self-triggering)."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._residual = np.zeros(0, dtype=np.int16)

    def stop(self) -> None:  # pragma: no cover
        """Stop and close the underlying audio stream."""
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self.clear()
