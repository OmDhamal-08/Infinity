"""Measure Phase 1 voice pipeline CPU, STT latency, and RSS memory."""

from __future__ import annotations

import statistics
import time

import numpy as np
import psutil

from infinity.config.settings import load_settings
from infinity.voice.audio import FRAME_SAMPLES, SAMPLE_RATE, resample_int16
from infinity.voice.model_manager import ModelManager
from infinity.voice.speech_to_text import SpeechToText
from infinity.voice.text_to_speech import PiperTTS
from infinity.voice.vad import SileroVad
from infinity.voice.wake_word import create_wake_word_detector


def main() -> None:
    settings = load_settings()
    manager = ModelManager(settings.resolved_model_dir)
    proc = psutil.Process()

    # 1. Idle detector benchmark: 60 s of low-amplitude synthetic noise
    rng = np.random.default_rng(42)
    num_frames = int(60.0 * SAMPLE_RATE / FRAME_SAMPLES)  # 750 frames = 60 s
    frames = [rng.integers(-200, 200, size=FRAME_SAMPLES, dtype=np.int16) for _ in range(num_frames)]

    if settings.voice.wake_word_engine == "openwakeword":
        detector_label = f"openWakeWord ({settings.voice.wake_word_model})"
        wake = create_wake_word_detector(settings.voice, manager)
        wall_start = time.perf_counter()
        cpu_start = time.process_time()
        for frame in frames:
            wake.process(frame)
        cpu_elapsed = time.process_time() - cpu_start
        wall_elapsed = time.perf_counter() - wall_start
    else:
        detector_label = "Silero VAD (STT wake gate)"
        vad = SileroVad(manager.vad_path())
        wall_start = time.perf_counter()
        cpu_start = time.process_time()
        for frame in frames:
            vad.probability(frame)
        cpu_elapsed = time.process_time() - cpu_start
        wall_elapsed = time.perf_counter() - wall_start

    audio_seconds = num_frames * FRAME_SAMPLES / SAMPLE_RATE
    rtf = wall_elapsed / audio_seconds
    cpu_pct_one_core = (cpu_elapsed / audio_seconds) * 100.0

    # 2. Synthesize ~2 s test utterance via Piper
    piper = PiperTTS(manager.piper_voice_path(settings.voice.piper_voice))
    raw_audio, piper_sr = piper.synthesize_int16("Hey Infinity, open Notepad please.")
    audio_16k = resample_int16(raw_audio, piper_sr, SAMPLE_RATE)
    utterance_s = audio_16k.size / SAMPLE_RATE

    # 3. STT load + median of 5 transcriptions
    stt = SpeechToText(settings.voice, settings.resolved_model_dir)
    t_load0 = time.perf_counter()
    stt.load()
    stt_load_s = time.perf_counter() - t_load0

    latencies: list[float] = []
    last_text = ""
    for _ in range(5):
        t0 = time.perf_counter()
        res = stt.transcribe(audio_16k)
        latencies.append(time.perf_counter() - t0)
        last_text = res.text

    rss_mb = proc.memory_info().rss / (1024 * 1024)

    print("Infinity Phase 1 Voice Benchmark")
    print("=" * 46)
    print(f"Idle detector             : {detector_label}")
    print(f"Idle audio simulated      : {audio_seconds:.1f} s ({num_frames} frames)")
    print(f"Idle real-time factor     : {rtf:.4f} (wall {wall_elapsed:.3f} s)")
    print(f"Idle CPU (1 core)         : {cpu_pct_one_core:.2f}%")
    print(f"STT active device         : {stt.active_device} ({stt.active_model_name})")
    print(f"STT load + warmup time    : {stt_load_s:.2f} s")
    print(f"STT utterance duration    : {utterance_s:.2f} s")
    print(f"STT median latency (5x)   : {statistics.median(latencies) * 1000:.1f} ms")
    print(f"STT sample transcript     : {last_text!r}")
    print(f"Process RSS (all loaded)  : {rss_mb:.1f} MB")


if __name__ == "__main__":
    main()
