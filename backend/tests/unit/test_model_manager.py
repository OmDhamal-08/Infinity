"""Unit tests for ModelManager URL derivation, status reporting, and missing-model errors."""

from __future__ import annotations

from pathlib import Path

import pytest

from infinity.voice.model_manager import ModelManager, ModelNotFoundError, piper_voice_urls

pytestmark = pytest.mark.unit


def test_piper_voice_urls_derivation() -> None:
    onnx_url, json_url = piper_voice_urls("en_GB-alan-medium")
    assert onnx_url == (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        "en/en_GB/alan/medium/en_GB-alan-medium.onnx"
    )
    assert json_url == onnx_url + ".json"

    with pytest.raises(ValueError, match="Invalid Piper voice name"):
        piper_voice_urls("badname")


def test_model_manager_status_and_missing_errors(tmp_path: Path) -> None:
    mgr = ModelManager(tmp_path)
    initial_stt = mgr.status(
        wake_word_engine="stt",
        whisper_model="small.en",
        piper_voice="en_GB-alan-medium",
    )
    assert set(initial_stt) == {"vad:silero_vad", "whisper:small.en", "piper:en_GB-alan-medium"}
    assert all(present is False for present in initial_stt.values())

    initial_oww = mgr.status(
        wake_word="hey_infinity",
        wake_word_engine="openwakeword",
        whisper_model="small.en",
        piper_voice="en_GB-alan-medium",
    )
    assert "wake_word:hey_infinity" in initial_oww
    assert all(present is False for present in initial_oww.values())

    with pytest.raises(ModelNotFoundError, match="infinity models download"):
        mgr.wake_word_path("hey_infinity")
    with pytest.raises(ModelNotFoundError, match="infinity models download"):
        mgr.melspec_path()
    with pytest.raises(ModelNotFoundError, match="infinity models download"):
        mgr.embedding_path()
    with pytest.raises(ModelNotFoundError, match="infinity models download"):
        mgr.vad_path()
    with pytest.raises(ModelNotFoundError, match="infinity models download"):
        mgr.piper_voice_path("en_GB-alan-medium")

    # Populate expected files and confirm status flips to True
    mgr.openwakeword_dir.mkdir(parents=True)
    for name in (
        "hey_infinity_v0.1.onnx",
        "melspectrogram.onnx",
        "embedding_model.onnx",
        "silero_vad.onnx",
    ):
        (mgr.openwakeword_dir / name).write_bytes(b"onnx")

    whisper_snap = (
        mgr.whisper_dir
        / "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo"
        / "snapshots"
        / "abc"
    )
    whisper_snap.mkdir(parents=True)
    (whisper_snap / "model.bin").write_bytes(b"bin")

    distil_snap = (
        mgr.whisper_dir / "models--Systran--faster-distil-whisper-large-v3" / "snapshots" / "def"
    )
    distil_snap.mkdir(parents=True)
    (distil_snap / "model.bin").write_bytes(b"bin")

    mgr.piper_dir.mkdir(parents=True)
    (mgr.piper_dir / "en_GB-alan-medium.onnx").write_bytes(b"onnx")
    (mgr.piper_dir / "en_GB-alan-medium.onnx.json").write_text("{}", encoding="utf-8")

    after_stt = mgr.status(
        wake_word_engine="stt",
        whisper_model="large-v3-turbo",
        piper_voice="en_GB-alan-medium",
    )
    assert all(present is True for present in after_stt.values())

    after_oww = mgr.status(
        wake_word="hey_infinity",
        wake_word_engine="openwakeword",
        whisper_model="large-v3-turbo",
        piper_voice="en_GB-alan-medium",
    )
    assert all(present is True for present in after_oww.values())
    assert mgr.whisper_model_present("turbo") is True
    assert mgr.whisper_model_present("distil-large-v3") is True
    assert mgr.wake_word_path("hey_infinity").name == "hey_infinity_v0.1.onnx"
    assert mgr.piper_voice_path("en_GB-alan-medium").name == "en_GB-alan-medium.onnx"
