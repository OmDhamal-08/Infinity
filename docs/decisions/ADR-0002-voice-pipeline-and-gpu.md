# ADR-0002: Local Voice Pipeline Architecture and Optional NVIDIA CUDA Acceleration

- **Status:** Accepted
- **Date:** 2026-12-06
- **Change ID:** `CHANGE-002`, `CHANGE-003`

## Context

Phase 1 introduces Infinity's local voice pipeline (microphone capture, wake-word detection, voice activity detection, speech-to-text, deterministic routing, safe application launching, and text-to-speech). The primary development machine has 16 GB RAM and a dedicated 8 GB NVIDIA GPU, while Infinity must also run cleanly on CPU-only Windows laptops without requiring a system-wide CUDA Toolkit installation.

## Decision

1. **Local `"Hey Infinity"` / `"Infinity"` wake activation (`wake_word_engine = "stt"` default, optional `openWakeWord` ONNX):**
   - Default mode runs Silero VAD ONNX (`silero_vad.onnx`) continuously on CPU at low overhead and uses `faster-whisper` keyword gating (`extract_wake_command()`) so users activate Infinity by saying `"Hey Infinity"` or `"Infinity"` — supporting both single-utterance commands (`"Hey Infinity, open Notepad"`) and wake-then-command follow-ups (`"Hey Infinity"` -> chime -> `"open Notepad"`), while silently ignoring unrelated speech.
   - Optional `openWakeWord` ONNX support (`wake_word_engine = "openwakeword"`, `wake_word_model = "hey_infinity"`) is preserved for dropping in a custom-trained `hey_infinity.onnx` model later (`FS-001`), alongside `--ptt` Push-to-Talk mode.
2. **Silero VAD via ONNX without PyTorch:**
   - Wrap `openwakeword.vad.VAD` (`silero_vad.onnx`, `frame_size=640`, which evenly divides 1280-sample frames) behind `SpeechProbability` and deterministic frame-counted `SpeechEndpointer` (`200 ms` start, `700 ms` silence end, `5 s` no-speech timeout, `15 s` max utterance, 4-frame preroll).
3. **CUDA auto-detection with pip-bundled NVIDIA wheels and automatic CPU fallback:**
   - Expose optional `[gpu]` extra (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12`) instead of requiring a system CUDA Toolkit install.
   - `cuda_support.register_nvidia_dll_dirs()` discovers `site-packages/nvidia/*/bin`, calls `os.add_dll_directory`, and prepends to `PATH` so `ctranslate2` can lazily load cuBLAS/cuDNN on Windows.
   - `SpeechToText.load()` selects `small.en` (`float16`) on CUDA when `ctranslate2.get_cuda_device_count() > 0` and `stt_device="auto"`, runs a 1-second silence warm-up to catch missing DLLs immediately, and automatically falls back to CPU (`base.en`, `int8`) if CUDA fails.
4. **Piper TTS behind `TextToSpeech` protocol with Windows SAPI fallback:**
   - Isolate `piper-tts` (GPL-3.0, imported as `piper_tts`) behind `TextToSpeech` and wrap it in `FallbackTTS` with `SapiTTS` (`pywin32`) so speech output degrades gracefully if Piper or its voice file is unavailable.
5. **Self-trigger suppression:**
   - `VoiceManager` ignores wake detections while speaking and clears the microphone queue plus resets the wake-word detector immediately after TTS playback completes.
6. **Allowlisted `ToolRegistry` seam and verified Win32 launching:**
   - Deterministic `CommandRouter` routes Phase 1 intents into `Assistant` -> `ToolRegistry` -> `OpenApplicationTool` / `GetTimeTool` / `GetDateTool`. Phase 5 Gemini function calling will plug into the same `ToolRegistry`.
   - `AppController` never uses `shell=True`, supports `exe`, `uri`, and `aumid` targets from `default_apps.toml` + `%APPDATA%\Infinity\apps.toml`, and verifies launched processes (with `verify="none"` for `explorer.exe`, which exits with code 1 even on success).

## Alternatives Considered

- **Installing `onnxruntime-gpu` or `torch`:** Rejected; wake word and VAD already run at 2.58% of one CPU core, and adding PyTorch or GPU ONNX Runtime would inflate disk and memory footprint without improving end-to-end latency.
- **System-wide CUDA Toolkit prerequisite:** Rejected; pip-installed `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` keep setup reproducible inside `.venv` without administrator rights.
- **Direct `os.system` / `shell=True` app launching:** Rejected for command-injection security reasons.

## Consequences

- **Positive:** Measured GPU STT median latency is under 0.5 s on `large-v3-turbo` (`float16`), idle Silero VAD CPU stays well under 5% of one core, users wake Infinity naturally with `"Hey Infinity"` / `"Infinity"`, and CPU-only laptops work automatically via `base.en` (`int8`) fallback.
- **Negative / Trade-offs:** Loading the CUDA runtime, cuBLAS/cuDNN DLLs, `large-v3-turbo`, Piper, and Silero VAD together uses ~1 GB host RSS (~1.6 GB GPU VRAM); users can set `INFINITY_VOICE__STT_DEVICE=cpu` to trade latency/accuracy for lower memory (`base.en`, `int8`).

## Addendum (`CHANGE-003`)

Following live listening tests, CUDA `"auto"` STT was upgraded from `small.en` to **`large-v3-turbo`** (`float16`) to significantly improve accent, proper-noun, and noisy-microphone recognition while keeping latency under 0.5 s on an 8 GB NVIDIA GPU. The pipeline also switched the default wake mode to Silero VAD + `faster-whisper` keyword-gated **`"Hey Infinity"` / `"Infinity"`** activation (`wake_word_engine = "stt"`), and added rolling `480 ms` pre-wake preroll handoff, excess trailing-silence trimming before Whisper, gentle audio gain normalization, dynamic app/command `initial_prompt` biasing, native-rate microphone resampling fallback, Push-to-Talk (`--ptt`), and live CLI diagnostics (`--verbose`, `mic-test`). CPU-only fallback remains `base.en` (`int8`).
