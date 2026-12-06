"""Unit tests for SpeechToText device resolution, CUDA fallback, and confidence scoring."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray

from infinity.config.settings import VoiceSettings
from infinity.voice.speech_to_text import (
    DEFAULT_CPU_MODEL,
    DEFAULT_CUDA_MODEL,
    SpeechToText,
    Transcription,
    build_initial_prompt,
    normalize_audio_for_stt,
    resolve_device,
    resolve_stt_model_name,
)

pytestmark = pytest.mark.unit


@dataclass
class _FakeSeg:
    text: str
    avg_logprob: float
    no_speech_prob: float


class _FakeWhisper:
    def __init__(
        self,
        segments: list[_FakeSeg] | None = None,
        *,
        fail_warmup: bool = False,
    ) -> None:
        self._segments = segments or []
        self._fail_warmup = fail_warmup
        self.last_kwargs: dict[str, Any] = {}
        self.last_audio: NDArray[np.float32] | None = None

    def transcribe(self, audio: Any, **kwargs: Any) -> tuple[list[_FakeSeg], object]:
        self.last_audio = audio
        self.last_kwargs = dict(kwargs)
        if self._fail_warmup:
            raise RuntimeError("cublas64_12.dll not found")
        return list(self._segments), object()


def test_resolve_device_and_model_name() -> None:
    assert resolve_device("cpu", lambda: 1) == ("cpu", "int8")
    assert resolve_device("cuda", lambda: 0) == ("cuda", "float16")
    assert resolve_device("auto", lambda: 1) == ("cuda", "float16")
    assert resolve_device("auto", lambda: 0) == ("cpu", "int8")

    assert resolve_stt_model_name(VoiceSettings(stt_model="auto"), lambda: 1) == DEFAULT_CUDA_MODEL
    assert resolve_stt_model_name(VoiceSettings(stt_model="auto"), lambda: 0) == DEFAULT_CPU_MODEL
    assert resolve_stt_model_name(VoiceSettings(stt_model="tiny.en"), lambda: 1) == "tiny.en"


def test_cuda_warmup_failure_falls_back_to_cpu(tmp_path: Path) -> None:
    calls: list[tuple[str, str, str]] = []
    cpu_fake = _FakeWhisper(
        segments=[
            _FakeSeg(" Open ", -0.2, 0.05),
            _FakeSeg("Notepad. ", -0.4, 0.15),
        ]
    )

    def factory(model_name: str, device: str, compute_type: str, root: Path) -> _FakeWhisper:
        del root
        calls.append((model_name, device, compute_type))
        if device == "cuda":
            return _FakeWhisper(fail_warmup=True)
        return cpu_fake

    prompt = build_initial_prompt(["Notepad", "VS Code"])
    stt = SpeechToText(
        VoiceSettings(stt_device="auto", stt_model="auto"),
        tmp_path,
        initial_prompt=prompt,
        model_factory=factory,
        cuda_count_fn=lambda: 1,
    )
    stt.load()
    assert stt.active_device == "cpu"
    assert stt.active_model_name == DEFAULT_CPU_MODEL
    assert calls == [
        (DEFAULT_CUDA_MODEL, "cuda", "float16"),
        (DEFAULT_CPU_MODEL, "cpu", "int8"),
    ]

    res = stt.transcribe(np.full(1600, 1000, dtype=np.int16))
    assert res.text == "Open Notepad."
    assert res.avg_logprob == pytest.approx(-0.3)
    assert res.no_speech_prob == pytest.approx(0.1)
    assert res.is_low_confidence is False
    assert "VS Code" in cpu_fake.last_kwargs["initial_prompt"]


def test_normalize_audio_boosts_quiet_speech_and_ignores_silence() -> None:
    silence = np.zeros(1600, dtype=np.float32)
    assert np.array_equal(normalize_audio_for_stt(silence), silence)

    near_silence = np.full(1600, 0.0005, dtype=np.float32)
    assert np.array_equal(normalize_audio_for_stt(near_silence), near_silence)

    quiet_speech = np.full(1600, 0.05, dtype=np.float32)
    boosted = normalize_audio_for_stt(quiet_speech)
    assert float(np.max(np.abs(boosted))) == pytest.approx(0.4, rel=1e-3)


def test_transcription_low_confidence_and_empty_audio(tmp_path: Path) -> None:
    assert Transcription("", -0.1, 0.0).is_low_confidence is True
    assert Transcription("hi", -1.5, 0.0).is_low_confidence is True
    assert Transcription("hi", -0.2, 0.8).is_low_confidence is True
    assert Transcription("open chrome", -1.1, 0.7).is_low_confidence is False

    stt = SpeechToText(
        VoiceSettings(stt_device="cpu"),
        tmp_path,
        model_factory=lambda *_: _FakeWhisper([]),
        cuda_count_fn=lambda: 0,
    )
    empty = stt.transcribe(np.zeros(0, dtype=np.int16))
    assert empty.is_low_confidence is True
    no_segs = stt.transcribe(np.ones(1280, dtype=np.int16))
    assert no_segs.is_low_confidence is True
