"""Local speech-to-text backed by faster-whisper with CUDA auto-detection and CPU fallback."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from infinity.config.settings import VoiceSettings
from infinity.voice.audio import SAMPLE_RATE
from infinity.voice.cuda_support import register_nvidia_dll_dirs

logger = logging.getLogger("infinity.voice.speech_to_text")

DEFAULT_CUDA_MODEL = "large-v3-turbo"
DEFAULT_CPU_MODEL = "base.en"

_DEFAULT_PROMPT_SUFFIX = "What time is it? What is today's date? Pause listening. Help. Shut down."


@dataclass(frozen=True)
class Transcription:
    """Result of transcribing an utterance."""

    text: str
    avg_logprob: float
    no_speech_prob: float
    min_avg_logprob: float = -1.2
    max_no_speech_prob: float = 0.75

    @property
    def is_low_confidence(self) -> bool:
        return (
            not self.text.strip()
            or self.avg_logprob < self.min_avg_logprob
            or self.no_speech_prob > self.max_no_speech_prob
        )


def build_initial_prompt(app_names: Sequence[str] | None = None) -> str:
    """Build a short Whisper vocabulary prompt covering registered apps and core commands."""
    cleaned = [name.strip() for name in (app_names or ()) if name and name.strip()]
    if cleaned:
        apps_clause = ", ".join(cleaned)
        return f"Hey Infinity, open {apps_clause}. {_DEFAULT_PROMPT_SUFFIX}"
    return f"Hey Infinity, open Notepad, Calculator, Chrome, VS Code. {_DEFAULT_PROMPT_SUFFIX}"


def normalize_audio_for_stt(
    audio_float: NDArray[np.float32],
    *,
    target_peak: float = 0.7,
    max_gain: float = 8.0,
    min_rms: float = 0.002,
) -> NDArray[np.float32]:
    """Gently normalize quiet speech audio while leaving near-silence untouched."""
    if audio_float.size == 0:
        return audio_float
    peak = float(np.max(np.abs(audio_float)))
    if peak < 1e-4:
        return audio_float
    rms = float(np.sqrt(np.mean(audio_float * audio_float)))
    if rms < min_rms or peak >= target_peak:
        return audio_float
    gain = min(target_peak / peak, max_gain)
    return np.clip(audio_float * gain, -1.0, 1.0).astype(np.float32, copy=False)


def _default_cuda_count() -> int:  # pragma: no cover
    try:
        import ctranslate2

        return int(ctranslate2.get_cuda_device_count())
    except Exception:
        return 0


def resolve_device(
    requested: str,
    cuda_count_fn: Callable[[], int] = _default_cuda_count,
) -> tuple[str, str]:
    """Resolve (device, default_compute_type) from settings and GPU availability."""
    if requested == "cpu":
        return "cpu", "int8"
    if requested == "cuda":
        return "cuda", "float16"
    if cuda_count_fn() > 0:
        return "cuda", "float16"
    return "cpu", "int8"


def resolve_stt_model_name(
    settings: VoiceSettings,
    cuda_count_fn: Callable[[], int] = _default_cuda_count,
) -> str:
    """Resolve the Whisper model size ('large-v3-turbo' on CUDA, 'base.en' on CPU when 'auto')."""
    if settings.stt_model != "auto":
        return settings.stt_model
    device, _ = resolve_device(settings.stt_device, cuda_count_fn)
    return DEFAULT_CUDA_MODEL if device == "cuda" else DEFAULT_CPU_MODEL


def _default_model_factory(
    model_name: str,
    device: str,
    compute_type: str,
    download_root: Path,
) -> Any:  # pragma: no cover
    from faster_whisper import WhisperModel

    download_root.mkdir(parents=True, exist_ok=True)
    return WhisperModel(
        model_name,
        device=device,
        compute_type=compute_type,
        download_root=str(download_root),
    )


class SpeechToText:
    """Loads faster-whisper lazily and transcribes in-memory int16 audio."""

    def __init__(
        self,
        settings: VoiceSettings,
        model_dir: Path,
        *,
        initial_prompt: str | None = None,
        model_factory: Callable[[str, str, str, Path], Any] | None = None,
        cuda_count_fn: Callable[[], int] | None = None,
    ) -> None:
        self._settings = settings
        self._whisper_dir = model_dir / "whisper"
        self._initial_prompt = (
            settings.stt_initial_prompt
            if settings.stt_initial_prompt is not None
            else (initial_prompt if initial_prompt is not None else build_initial_prompt())
        )
        self._model_factory = model_factory or _default_model_factory
        self._cuda_count_fn = cuda_count_fn or _default_cuda_count
        self._model: Any = None
        self._active_device: str = "unloaded"
        self._active_model_name: str = ""

    @property
    def active_device(self) -> str:
        return self._active_device

    @property
    def active_model_name(self) -> str:
        return self._active_model_name

    def _warmup(self, model: Any) -> None:
        # CTranslate2 loads cuBLAS/cuDNN lazily on first inference, so warm up now.
        silence = np.zeros(SAMPLE_RATE, dtype=np.float32)
        segments, _ = model.transcribe(
            silence,
            language=self._settings.stt_language,
            beam_size=1,
            vad_filter=False,
            condition_on_previous_text=False,
        )
        list(segments)

    def load(self) -> None:
        """Load and warm up the Whisper model, falling back to CPU if CUDA fails in auto mode."""
        if self._model is not None:
            return

        register_nvidia_dll_dirs()
        device, default_compute = resolve_device(self._settings.stt_device, self._cuda_count_fn)
        compute_type = (
            default_compute
            if self._settings.stt_compute_type == "auto"
            else self._settings.stt_compute_type
        )
        model_name = (
            (DEFAULT_CUDA_MODEL if device == "cuda" else DEFAULT_CPU_MODEL)
            if self._settings.stt_model == "auto"
            else self._settings.stt_model
        )

        try:
            model = self._model_factory(model_name, device, compute_type, self._whisper_dir)
            self._warmup(model)
            self._model = model
            self._active_device = device
            self._active_model_name = model_name
            logger.info("Loaded Whisper model '%s' on %s (%s).", model_name, device, compute_type)
            return
        except Exception as exc:
            if device != "cuda" or self._settings.stt_device != "auto":
                raise
            logger.warning("CUDA STT initialization failed (%s); falling back to CPU int8.", exc)

        fallback_model = (
            DEFAULT_CPU_MODEL if self._settings.stt_model == "auto" else self._settings.stt_model
        )
        model = self._model_factory(fallback_model, "cpu", "int8", self._whisper_dir)
        self._warmup(model)
        self._model = model
        self._active_device = "cpu"
        self._active_model_name = fallback_model
        logger.info("Loaded Whisper model '%s' on cpu (int8 fallback).", fallback_model)

    def transcribe(self, audio_int16: NDArray[np.int16]) -> Transcription:
        """Transcribe a 16 kHz mono int16 numpy array in memory."""
        if self._model is None:
            self.load()
        assert self._model is not None

        min_logprob = self._settings.stt_min_avg_logprob
        max_no_speech = self._settings.stt_max_no_speech_prob

        if audio_int16.size == 0:
            return Transcription(
                text="",
                avg_logprob=-10.0,
                no_speech_prob=1.0,
                min_avg_logprob=min_logprob,
                max_no_speech_prob=max_no_speech,
            )

        audio_float = audio_int16.astype(np.float32) / 32768.0
        if self._settings.audio_normalize:
            audio_float = normalize_audio_for_stt(audio_float)

        transcribe_kwargs: dict[str, Any] = {
            "language": self._settings.stt_language,
            "beam_size": self._settings.stt_beam_size,
            "vad_filter": False,
            "condition_on_previous_text": False,
        }
        if self._initial_prompt:
            transcribe_kwargs["initial_prompt"] = self._initial_prompt

        segments_iter, _ = self._model.transcribe(audio_float, **transcribe_kwargs)
        segments = list(segments_iter)
        if not segments:
            return Transcription(
                text="",
                avg_logprob=-10.0,
                no_speech_prob=1.0,
                min_avg_logprob=min_logprob,
                max_no_speech_prob=max_no_speech,
            )

        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        avg_logprob = float(sum(seg.avg_logprob for seg in segments) / len(segments))
        no_speech_prob = float(sum(seg.no_speech_prob for seg in segments) / len(segments))
        return Transcription(
            text=text,
            avg_logprob=avg_logprob,
            no_speech_prob=no_speech_prob,
            min_avg_logprob=min_logprob,
            max_no_speech_prob=max_no_speech,
        )
