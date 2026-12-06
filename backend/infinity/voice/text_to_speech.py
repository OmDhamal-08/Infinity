"""Text-to-speech protocol with local Piper neural TTS and Windows SAPI fallback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from infinity.config.settings import VoiceSettings
from infinity.voice.model_manager import ModelManager, ModelNotFoundError

logger = logging.getLogger("infinity.voice.text_to_speech")


class TextToSpeech(Protocol):
    """Blocking speech output interface."""

    def speak(self, text: str) -> None: ...
    def stop(self) -> None: ...


class PiperTTS:  # pragma: no cover
    """Local neural TTS backed by piper-tts (isolated behind TextToSpeech protocol)."""

    def __init__(self, voice_path: Path) -> None:
        self._voice_path = voice_path
        self._voice: Any = None

    def _ensure_loaded(self) -> Any:
        if self._voice is None:
            import piper_tts

            self._voice = piper_tts.PiperVoice.load(self._voice_path)
        return self._voice

    def synthesize_int16(self, text: str) -> tuple[NDArray[np.int16], int]:
        """Synthesize text to a 1-D int16 PCM array and its sample rate."""
        voice = self._ensure_loaded()
        chunks: list[NDArray[np.int16]] = []
        sample_rate = int(voice.config.sample_rate)
        for chunk in voice.synthesize(text):
            sample_rate = int(chunk.sample_rate)
            chunks.append(chunk.audio_int16_array)
        if not chunks:
            return np.zeros(0, dtype=np.int16), sample_rate
        return np.concatenate(chunks).astype(np.int16, copy=False), sample_rate

    def speak(self, text: str) -> None:
        if not text.strip():
            return
        import sounddevice as sd

        audio, sample_rate = self.synthesize_int16(text)
        if audio.size == 0:
            return
        sd.play(audio, samplerate=sample_rate)
        sd.wait()

    def stop(self) -> None:
        import sounddevice as sd

        sd.stop()


class SapiTTS:  # pragma: no cover
    """Built-in Windows SAPI fallback via pywin32 (zero extra dependencies)."""

    def speak(self, text: str) -> None:
        if not text.strip():
            return
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voice.Speak(text)
        finally:
            pythoncom.CoUninitialize()

    def stop(self) -> None:
        pass


class FallbackTTS:
    """Delegates to primary TTS and permanently switches to fallback on first failure."""

    def __init__(self, primary: TextToSpeech, fallback: TextToSpeech) -> None:
        self._primary = primary
        self._fallback = fallback
        self._use_fallback = False

    @property
    def using_fallback(self) -> bool:
        return self._use_fallback

    def speak(self, text: str) -> None:
        if self._use_fallback:
            self._fallback.speak(text)
            return
        try:
            self._primary.speak(text)
        except Exception as exc:
            logger.warning("Primary TTS failed (%s); switching to fallback TTS.", exc)
            self._use_fallback = True
            self._fallback.speak(text)

    def stop(self) -> None:
        active = self._fallback if self._use_fallback else self._primary
        active.stop()


def create_tts(
    settings: VoiceSettings,
    model_manager: ModelManager,
) -> TextToSpeech:  # pragma: no cover
    """Construct configured TTS engine with automatic Windows SAPI fallback."""
    sapi = SapiTTS()
    if settings.tts_engine == "sapi":
        return sapi

    try:
        import piper_tts  # noqa: F401

        voice_path = model_manager.piper_voice_path(settings.piper_voice)
    except (ImportError, ModelNotFoundError) as exc:
        logger.warning("Piper TTS unavailable (%s); using Windows SAPI fallback.", exc)
        return sapi

    return FallbackTTS(primary=PiperTTS(voice_path), fallback=sapi)
