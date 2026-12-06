"""Integration round-trip test: Piper TTS -> Silero VAD -> faster-whisper STT -> CommandRouter."""

from __future__ import annotations

import numpy as np
import pytest

from infinity.config.settings import VoiceSettings
from infinity.core.command_router import CommandRouter
from infinity.voice.audio import FRAME_SAMPLES, SAMPLE_RATE, resample_int16
from infinity.voice.model_manager import ModelManager
from infinity.voice.speech_to_text import SpeechToText, resolve_stt_model_name
from infinity.voice.text_to_speech import PiperTTS
from infinity.voice.vad import EndpointEvent, SileroVad, SpeechEndpointer
from tests.conftest import REAL_MODEL_DIR

pytestmark = pytest.mark.integration


def test_piper_vad_whisper_router_roundtrip() -> None:
    voice_settings = VoiceSettings()
    manager = ModelManager(REAL_MODEL_DIR)
    stt_model_name = resolve_stt_model_name(voice_settings)
    statuses = manager.status(
        wake_word=voice_settings.wake_word_model,
        wake_word_engine=voice_settings.wake_word_engine,
        whisper_model=stt_model_name,
        piper_voice=voice_settings.piper_voice,
    )
    if not all(statuses.values()):
        pytest.skip(f"Local voice models not downloaded in {REAL_MODEL_DIR}: {statuses}")

    # 1. Synthesize "Hey Infinity, open notepad" with Piper
    piper = PiperTTS(manager.piper_voice_path(voice_settings.piper_voice))
    raw_audio, piper_sr = piper.synthesize_int16("Hey Infinity, open notepad")
    assert raw_audio.size > 0

    # 2. Resample to 16 kHz
    audio_16k = resample_int16(raw_audio, piper_sr, SAMPLE_RATE)

    # 3. Verify real SileroVad + SpeechEndpointer detects speech start and end
    silero = SileroVad(manager.vad_path())
    endpointer = SpeechEndpointer(silero, speech_start_ms=200, silence_end_ms=700)
    lead_silence = np.zeros(SAMPLE_RATE // 4, dtype=np.int16)
    trail_silence = np.zeros(SAMPLE_RATE, dtype=np.int16)
    padded = np.concatenate([lead_silence, audio_16k, trail_silence])

    ended = False
    for idx in range(0, padded.size - FRAME_SAMPLES + 1, FRAME_SAMPLES):
        evt = endpointer.push(padded[idx : idx + FRAME_SAMPLES])
        if evt == EndpointEvent.SPEECH_ENDED:
            ended = True
            break
    assert ended is True

    # 4. Transcribe with faster-whisper (auto device) and route
    stt = SpeechToText(voice_settings, REAL_MODEL_DIR)
    stt.load()
    transcription = stt.transcribe(endpointer.audio())
    assert not transcription.is_low_confidence

    intent = CommandRouter().route(transcription.text)
    assert intent.name == "open_app"
    assert intent.slots.get("app") == "notepad"
