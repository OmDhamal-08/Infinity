# Infinity — Development Changelog

All notable project changes are recorded here in chronological order with a unique, non-reusable Change ID (`CHANGE-001`, `CHANGE-002`, ...). Historical entries must never be overwritten or deleted.

---

## CHANGE-001 — Phase 0: Project Foundation

- **Date:** 2026-12-06
- **Feature / Modification:** Initial Infinity repository setup, Python 3.11 backend foundation (`infinity`), developer scripts, Windows CI workflow, and canonical documentation.
- **Reason for Change:** Establish a clean, testable, well-documented engineering baseline before implementing Phase 1 (Voice Foundation).
- **Files Created:**
  - `.gitignore`, `.gitattributes`, `.editorconfig`, `.env.example`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`
  - `docs/development-standards.md`, `docs/security.md`, `docs/implementation-roadmap.md`, `docs/decisions/ADR-0001-technology-stack.md`
  - `.github/workflows/backend-ci.yml`
  - `scripts/setup.ps1`, `scripts/check.ps1`, `scripts/run_dev.ps1`
  - `backend/pyproject.toml`
  - `backend/infinity/__init__.py`, `backend/infinity/__main__.py`
  - `backend/infinity/config/__init__.py`, `backend/infinity/config/paths.py`, `backend/infinity/config/settings.py`
  - `backend/infinity/utils/__init__.py`, `backend/infinity/utils/logging.py`
  - `backend/tests/conftest.py`, `backend/tests/unit/test_cli.py`, `backend/tests/unit/test_logging.py`, `backend/tests/unit/test_paths.py`, `backend/tests/unit/test_settings.py`
- **Files Modified:** None
- **Files Deleted:** None
- **Implementation Summary:**
  - Configured Python 3.11 backend package (`infinity`) with `pydantic` and `pydantic-settings` (`INFINITY_` env prefix, TOML + `.env` + env + init precedence) and Windows `%APPDATA%\Infinity` / `%LOCALAPPDATA%\Infinity` path resolution.
  - Added idempotent rotating file + console logging (`infinity.log`, `RotatingFileHandler`, 5 MB x 5) and `infinity` CLI (`info`, `--version`).
  - Added isolated pytest unit tests, Ruff lint/format config, Pyright standard-mode type checking, PowerShell scripts, and GitHub Actions Windows CI.
  - Authored canonical documentation (`PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`) and `ADR-0001`.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check .`, `ruff format --check .`, `pyright`, `pytest -m "not hardware" --cov=infinity`)
  - `.\scripts\run_dev.ps1 --version` and `.\scripts\run_dev.ps1 info`
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (12 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings)
  - `pytest`: 16 passed; 96% coverage across `infinity`
  - CLI `--version` printed `Infinity 0.1.0`; CLI `info` resolved paths under `%LOCALAPPDATA%\Infinity`
- **Current Status:** Completed

---

## CHANGE-002 — Phase 1: Voice Foundation

- **Date:** 2026-12-06
- **Feature / Modification:** Implemented complete local voice pipeline, deterministic offline command router, allowlisted tool registry, TOML application registry, verified Windows application launcher, interactive text REPL and voice CLI commands, model download manager, optional NVIDIA CUDA acceleration with automatic CPU fallback, unit/integration tests, and voice benchmark script.
- **Reason for Change:** Deliver Phase 1 of the development roadmap: a working local-first Windows voice assistant capable of recognizing offline commands and safely launching applications.
- **Files Created:**
  - `backend/infinity/core/__init__.py`, `events.py`, `intents.py`, `tool_registry.py`, `command_router.py`, `assistant.py`, `bootstrap.py`
  - `backend/infinity/core/tools/__init__.py`, `system_tools.py`, `app_tools.py`
  - `backend/infinity/automation/__init__.py`, `default_apps.toml`, `app_registry.py`, `app_controller.py`
  - `backend/infinity/voice/__init__.py`, `audio.py`, `cuda_support.py`, `model_manager.py`, `microphone.py`, `wake_word.py`, `vad.py`, `chime.py`, `speech_to_text.py`, `text_to_speech.py`, `voice_manager.py`
  - `backend/tests/unit/test_app_controller.py`, `test_app_registry.py`, `test_assistant.py`, `test_audio.py`, `test_command_router.py`, `test_cuda_support.py`, `test_endpointer.py`, `test_events.py`, `test_model_manager.py`, `test_speech_to_text.py`, `test_system_tools.py`, `test_tool_registry.py`, `test_tts.py`, `test_voice_manager.py`, `test_wake_word.py`
  - `backend/tests/integration/test_voice_roundtrip.py`
  - `scripts/benchmark_voice.py`
  - `docs/decisions/ADR-0002-voice-pipeline-and-gpu.md`
- **Files Modified:**
  - `backend/pyproject.toml` (bumped to `0.2.0`, added Phase 1 runtime deps, `[gpu]` extra, package-data)
  - `backend/infinity/__init__.py` (`__version__ = "0.2.0"`)
  - `backend/infinity/config/settings.py`, `backend/infinity/__main__.py`
  - `backend/tests/conftest.py`, `backend/tests/unit/test_settings.py`, `backend/tests/unit/test_cli.py`
  - `.env.example`, `.github/workflows/backend-ci.yml`, `scripts/setup.ps1`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Implementation Summary:**
  - Built transport-agnostic `Assistant`, `EventBus`, `CommandRouter`, and allowlisted `ToolRegistry` with `GetTimeTool`, `GetDateTool`, and `OpenApplicationTool`.
  - Built TOML `AppRegistry` (packaged `default_apps.toml` + optional user `apps.toml`, exact + fuzzy matching) and non-shell `AppController` (`exe`, `uri`, `aumid`, process launch verification including `explorer.exe` `verify="none"`).
  - Built local voice pipeline: `MicrophoneStream` (16 kHz mono int16, 80 ms frames), `SileroVad` (`frame_size=640`) + frame-counted `SpeechEndpointer`, `WakeWordDetector`, `SpeechToText` (`faster-whisper` with NVIDIA CUDA auto-detect + warmup + CPU `int8` fallback), `PiperTTS` + `SapiTTS` + `FallbackTTS`, `play_chime`, and `VoiceManager` with self-trigger suppression and mic reconnect backoff.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check .`, `ruff format --check .`, `pyright`, `pytest -m "not hardware" --cov=infinity`)
  - CLI smoke tests: `info`, `models status`, `text`
- **Test Results:**
  - `ruff check`, `ruff format --check`, `pyright`: Passed (0 errors)
  - `pytest`: 84 passed (83 unit + 1 integration round-trip); 94% coverage
- **Current Status:** Completed

---

## CHANGE-003 — Voice Listening Accuracy Upgrade (`large-v3-turbo`) & `"Hey Infinity"` Wake Mode

- **Date:** 2026-12-06
- **Feature / Modification:** Upgraded local CUDA speech-to-text default from `small.en` to `large-v3-turbo`, switched default wake activation to Silero VAD + `faster-whisper` keyword-gated `"Hey Infinity"` / `"Infinity"` mode (`wake_word_engine = "stt"`), hardened wake-to-command audio capture and VAD trimming, added native-rate microphone resampling and live CLI diagnostics (`--verbose`, `--device`, `--ptt`, `mic-test`), broadened offline command/app matching, and created `FUTURE_SCOPE.md`.
- **Reason for Change:** Improve live speech recognition accuracy on accents/short commands, activate Infinity naturally with `"Hey Infinity"` / `"Infinity"` without external branding, add microphone diagnostics, and establish the canonical future-scope backlog (`FUTURE_SCOPE.md`).
- **Files Created:**
  - `FUTURE_SCOPE.md`
- **Files Modified:**
  - `.agents/rules/master-project-rules.md`
  - `backend/infinity/config/settings.py` (added `wake_word_engine`, `wake_phrases`, `wake_preroll_ms`, `wake_chime_enabled`, `stt_initial_prompt`, `stt_min_avg_logprob`, `stt_max_no_speech_prob`, `audio_normalize`; set `wake_word_model = "hey_infinity"`; tuned VAD defaults `0.45` / `160 ms` / `1000 ms`)
  - `backend/infinity/voice/speech_to_text.py` (switched CUDA `auto` default to `large-v3-turbo` with CPU `base.en` fallback; added `normalize_audio_for_stt()`, `build_initial_prompt()`, and configurable confidence thresholds)
  - `backend/infinity/voice/model_manager.py` (added `ensure_vad()`, engine-aware `status()`, custom-model-safe `ensure_wake_word()`, and exact `faster_whisper.utils._MODELS` cache resolution)
  - `backend/infinity/voice/vad.py` (added `seed_preroll()` and excess trailing-silence trimming in `SpeechEndpointer.audio()`)
  - `backend/infinity/voice/voice_manager.py` (added default STT keyword-gated `"Hey Infinity"` wake mode with inline execution and wake-only chime + follow-up capture, rolling pre-wake preroll handoff, Push-to-Talk `trigger_listen()`, and optional `on_transcription`/`on_response` callbacks)
  - `backend/infinity/voice/microphone.py` (added `host_api` and `is_default` metadata, `measure_audio_levels()`, and automatic native-rate capture with 16 kHz resampling fallback)
  - `backend/infinity/core/bootstrap.py` (wired dynamic app-registry `initial_prompt`, `wake_word_engine`, `wake_phrases`, `wake_preroll_frames`, `wake_chime_enabled`, `use_wake_word`, and interactive callbacks)
  - `backend/infinity/__main__.py` (enriched `info` and `devices`, engine-aware `models`, live voice state output, `--device`/`--verbose`/`--ptt` flags, and `mic-test` subcommand)
  - `backend/infinity/core/command_router.py` (added `extract_wake_command()` with word-boundary checks, stripped spoken filler words/trailing modifiers, and expanded natural phrasing patterns)
  - `backend/infinity/automation/app_registry.py` (added unambiguous compact and token-subset resolution before `difflib` fuzzy matching)
  - `backend/tests/unit/test_assistant.py`, `test_app_registry.py`, `test_audio.py`, `test_cli.py`, `test_command_router.py`, `test_endpointer.py`, `test_model_manager.py`, `test_settings.py`, `test_speech_to_text.py`, `test_voice_manager.py`, `test_wake_word.py`
  - `backend/tests/integration/test_voice_roundtrip.py`, `scripts/benchmark_voice.py`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `docs/decisions/ADR-0001-technology-stack.md`, `docs/decisions/ADR-0002-voice-pipeline-and-gpu.md`, `docs/implementation-roadmap.md`
- **Implementation Summary:**
  - Switched default wake mode to Silero VAD ONNX + `faster-whisper` keyword gating (`"Hey Infinity"` / `"Infinity"`) supporting both single-utterance commands (`"Hey Infinity, open Notepad"`) and wake-only follow-up listening (`"Hey Infinity"` -> chime -> command), while silently ignoring unrelated speech.
  - Preserved optional `openWakeWord` ONNX mode (`wake_word_engine = "openwakeword"`, `wake_word_model = "hey_infinity"`) for future custom wake-word models (`FS-001`) and `--ptt` Push-to-Talk mode.
  - Upgraded CUDA `auto` STT model to `large-v3-turbo` (`float16`), added peak/RMS gain normalization, dynamic vocabulary `initial_prompt`, native-rate mic resampling fallback, `mic-test`, and broader offline command/app matching.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check .`, `ruff format --check .`, `pyright`, unit `pytest --cov=infinity`)
  - Real-model integration test: `python -m pytest tests/integration/test_voice_roundtrip.py -v`
  - Case-insensitive repository audit confirming zero legacy name references across tracked files
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (52 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` unit suite: **106 passed** in 3.54 s (**93% coverage** across `infinity`)
  - `pytest` real-model integration round-trip (`"Hey Infinity, open notepad"` via Piper -> Silero VAD -> `faster-whisper large-v3-turbo` CUDA -> `CommandRouter`): **1 passed** in 11.28 s
  - Repository audit: **0** legacy name references across all tracked files
- **Current Status:** Completed

---

## CHANGE-004 — Wake-Phrase Tolerance, Two-Step Polish & Natural Phrasings

- **Date:** 2026-12-06
- **Feature / Modification:** Improved live `"Hey Infinity"` wake detection for soft-H Whisper transcriptions (`"A Infinity"` / `"Ay Infinity"` / `"Eh Infinity"` / `"Oh Infinity"`), sped up two-step wake response (`silence_end_ms` `1000 ms -> 750 ms`), kept `VoiceManager` listening on stray greetings/repeated wake words during follow-up capture, and expanded natural/Indian-English time and date phrasings.
- **Reason for Change:** Live `--verbose` voice testing showed `large-v3-turbo` transcribing cleanly (`logprob -0.19` to `-0.45`), while soft-H `"A Infinity."` missed wake detection, the ~1.5 s two-step pause caused stray `"Hey."` errors, and natural phrasings like `"Can you tell the time?"` and `"What time it is?"` fell through `_TIME_RE`.
- **Files Created:** None
- **Files Modified:**
  - `backend/infinity/config/settings.py` (added soft-H wake phrase variants; reduced default `silence_end_ms` from `1000` to `750`)
  - `backend/infinity/voice/vad.py` (aligned `SpeechEndpointer` default `silence_end_ms` to `750`)
  - `backend/infinity/core/command_router.py` (added soft-H greeting lead-ins to `extract_wake_command()`, added `is_stray_wake_or_greeting()`, and broadened `_TIME_RE` and `_DATE_RE` for `"tell the time"`, `"what time it is"`, `"what date/day it is"`)
  - `backend/infinity/voice/voice_manager.py` (added soft-H wake phrase defaults; kept `VoiceState.CAPTURING` active when a stray greeting or repeated wake-only phrase is heard after wake-up)
  - `backend/tests/unit/test_command_router.py`, `backend/tests/unit/test_voice_manager.py`
  - `CHANGELOG.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - `extract_wake_command()` now strips leading soft-H greeting variants (`"a"`, `"ay"`, `"eh"`, `"oh"`) before checking wake phrases while preserving word boundaries so unrelated phrases like `"a car parked outside"` never false-trigger.
  - `VoiceManager` checks `is_stray_wake_or_greeting()` while in `CAPTURING` so an accidental `"Hey."` or repeated `"A Infinity."` right after wake-up keeps listening instead of replying `"Sorry, I can't do that yet."`.
  - `_TIME_RE` and `_DATE_RE` now recognize `"Can you tell the time?"`, `"What time it is?"`, `"Can you tell the date?"`, and `"What day/date it is?"`.
- **Tests Performed:**
  - `ruff check .`, `ruff format --check .`, `pyright`, and `pytest -m "not hardware and not integration" --cov=infinity`
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (52 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` unit suite: **117 passed** in 8.99 s (**94% coverage** across `infinity`; `command_router.py`, `vad.py`, and `settings.py` at 100%)
- **Current Status:** Completed (ready for user live-voice re-test)
