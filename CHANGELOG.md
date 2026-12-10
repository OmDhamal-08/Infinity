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
- **Current Status:** Completed (merged to `main` via PR #1)

---

## CHANGE-005 — Phase 2: Desktop Application (Tauri 2 + React + FastAPI Sidecar)

- **Date:** 2026-12-07
- **Feature / Modification:** Implemented the Phase 2 Windows desktop application comprising an authenticated loopback FastAPI + WebSocket backend sidecar (`infinity serve`), atomic `config.toml` persistence, a thin Tauri 2 Rust desktop shell with Windows Job Object sidecar management, system tray, single-instance locking, Windows autostart, interactive nudge window, a solid-color dark/light React + TypeScript UI (Home, Voice Assistant, Settings with `FS-003` mic calibration), PyInstaller `--onedir` sidecar packaging, and desktop CI.
- **Reason for Change:** Deliver Phase 2 of the implementation roadmap: a lightweight, privacy-respecting Windows desktop UI connected securely to the local Python voice and automation engine.
- **Files Created:**
  - `backend/infinity/config/writer.py`
  - `backend/infinity/api/__init__.py`, `app.py`, `events_ws.py`, `runtime.py`, `schemas.py`, `security.py`
  - `backend/sidecar_entry.py`, `backend/infinity_sidecar.spec`
  - `backend/tests/unit/test_api_routes.py`, `test_api_security.py`, `test_api_ws.py`, `test_config_writer.py`
  - `backend/tests/integration/test_sidecar_e2e.py`
  - `desktop/package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `vitest.config.ts`, `index.html`
  - `desktop/src/main.tsx`, `App.tsx`, `index.css`, `vite-env.d.ts`, `types/api.ts`
  - `desktop/src/lib/api.ts`, `tauri.ts`, `utils.ts`, `ws.ts`, `stores/appStore.ts`
  - `desktop/src/components/ui/Badge.tsx`, `Button.tsx`, `Card.tsx`, `Switch.tsx`
  - `desktop/src/components/layout/AppShell.tsx`, `StatusBar.tsx`
  - `desktop/src/pages/HomePage.tsx`, `VoicePage.tsx`, `SettingsPage.tsx`, `NudgePage.tsx`, `PlaceholderPage.tsx`
  - `desktop/src/__tests__/setup.ts`, `App.test.tsx`
  - `desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `build.rs`, `tauri.conf.json`, `capabilities/default.json`
  - `desktop/src-tauri/icons/32x32.png`, `128x128.png`, `128x128@2x.png`, `icon.png`, `icon.ico`
  - `desktop/src-tauri/resources/backend/README.txt`
  - `desktop/src-tauri/src/main.rs`, `lib.rs`, `sidecar.rs`, `tray.rs`, `nudge.rs`
  - `scripts/build_sidecar.ps1`, `scripts/dev_desktop.ps1`
  - `docs/decisions/ADR-0003-desktop-bridge-and-sidecar.md`
  - `.github/workflows/desktop-ci.yml`
- **Files Modified:**
  - `backend/pyproject.toml` (bumped to `0.3.0`; added `fastapi`, `uvicorn[standard]`, `tomli-w`, `httpx`, `[packaging]` `pyinstaller`)
  - `backend/infinity/__init__.py` (`__version__ = "0.3.0"`)
  - `backend/infinity/__main__.py` (added `serve` subcommand with `--host`, `--port`, `--token-stdin`, `--no-console-log`)
  - `backend/infinity/config/settings.py` (added `DesktopSettings` with `auto_start_voice = False` Standby default)
  - `backend/infinity/automation/app_registry.py` (added `AppRegistry.entries()`)
  - `backend/infinity/core/events.py` (added `unsubscribe`, `subscribe_all`, and UI/settings event constants)
  - `backend/tests/unit/test_cli.py`
  - `scripts/check.ps1`, `.gitignore`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `FUTURE_SCOPE.md` (`FS-003` marked Completed), `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Built hardened loopback API (`127.0.0.1:0`, stdin per-launch bearer token, constant-time Bearer auth, pure ASGI `HostHeaderMiddleware`, strict Tauri-origin CORS, first-message authenticated WebSocket `/api/v1/events`) and thread-safe `BackendRuntime` defaulting to Standby on launch.
  - Added atomic TOML persistence (`writer.py`) with Pydantic validation before disk writes.
  - Built thin Tauri 2 Rust shell (`sidecar.rs` with Win32 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` Job Object cleanup, `tray.rs`, `nudge.rs`, single-instance, autostart, and OS notifications).
  - Built solid-color dark/light React + TypeScript desktop interface (Home workspace, Voice Assistant, Settings with interactive 3-second Mic & STT calibration, and bottom-right interactive Nudge window).
  - Packaged standalone PyInstaller `--onedir` sidecar (`infinity-backend.exe` + `_internal/`, `367.9 MB`) and updated unified quality scripts and CI.
- **Tests Performed:**
  - Full quality suite: `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
  - PyInstaller `--onedir` build (`.\scripts\build_sidecar.ps1`) + standalone packaged sidecar E2E smoke test (`INFINITY_READY`, 401 unauth check, authenticated `/api/v1/health`, `/api/v1/apps`, `/api/v1/commands`, `/api/v1/shutdown` exit 0)
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (65 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` (backend unit + integration): **134 passed** (132 unit + live sidecar E2E + real-model CUDA voice round-trip), **92% coverage** across `infinity`
  - Frontend: `tsc --noEmit` Passed (0 errors); `vitest run` **3 passed**; `vite build` Passed (3.98 s)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (0 warnings)
  - Packaged PyInstaller `--onedir` sidecar (`367.9 MB`): Ready on `127.0.0.1` in `5.27 s`, authenticated endpoints & clean exit `0` verified
- **Current Status:** Completed (merged to `main` via PR #2)

---

## CHANGE-006 — Phase 3: Extended Desktop Automation, Smart Target Resolution & Declarative Workflows

- **Date:** 2026-12-07
- **Feature / Modification:** Implemented Phase 3 desktop automation: atomic `apps.toml` CRUD & hot-reloading `AppStore`, on-demand Windows Start Menu/Store app discovery (`FS-004`), live dynamic Chrome/Edge profile-name resolution & `--profile-directory` launching (zero hardcoded profile numbers), Gmail `mail/u/N` shortcuts, Website bookmarks, safe non-destructive file/folder operations & bookmarks (`automation.toml`), Unified Smart Target Resolver (`target_resolver.py` with singular/plural matching and cross-type disambiguation), declarative multi-step verified workflows (`workflows.toml`, starter Placement Workspace template, real-time WebSocket step verification), Phase 3 `ToolRegistry` tools & voice/text intents, FastAPI endpoints, and the full Desktop Automation & Workflows UI (`AutomationPage.tsx` with friendly profile dropdowns and one-click live profile buttons).
- **Reason for Change:** Deliver Phase 3 of the implementation roadmap so users can manage Windows apps visually, open Chrome/Edge profiles and Gmail accounts naturally by live profile name, bookmark websites and folders, resolve plain `"open <target>"` commands cleanly across all entity types offline, and execute verified multi-step workspace workflows by voice or GUI.
- **Files Created:**
  - `backend/infinity/automation/app_store.py`, `app_discovery.py`, `browser_controller.py`, `file_controller.py`, `automation_store.py`, `target_resolver.py`, `workflow_engine.py`
  - `backend/infinity/core/tools/browser_tools.py`, `file_tools.py`, `workflow_tools.py`
  - `backend/tests/unit/test_app_store.py`, `test_browser_controller.py`, `test_file_controller.py`, `test_target_resolver.py`, `test_workflow_engine.py`, `test_automation_api.py`
  - `backend/tests/integration/test_placement_workflow_e2e.py`
  - `desktop/src/pages/AutomationPage.tsx`
  - `desktop/src/__tests__/AutomationPage.test.tsx`
  - `docs/decisions/ADR-0004-desktop-automation-and-workflows.md`
- **Files Modified:**
  - `backend/pyproject.toml`, `backend/infinity/__init__.py` (bumped to `0.4.0`)
  - `backend/infinity/config/settings.py` (added `resolved_automation_file` and `resolved_workflows_file`)
  - `backend/infinity/core/events.py` (added `WORKFLOW_STARTED`, `WORKFLOW_STEP_COMPLETED`, `WORKFLOW_COMPLETED`)
  - `backend/infinity/core/tools/app_tools.py` (accepted live `AppResolver` protocol)
  - `backend/infinity/core/command_router.py`, `assistant.py`, `bootstrap.py`
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py` (added apps CRUD/discovery, live browser profiles & launch, Gmail/website/folder shortcuts, and workflow CRUD/template/run routes + `DELETE` CORS method)
  - `desktop/package.json`, `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/tauri.conf.json` (bumped to `0.4.0`)
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `components/layout/AppShell.tsx`, `App.tsx`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `FUTURE_SCOPE.md` (`FS-004` marked Completed), `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Built zero-new-dependency automation layer (`AppStore`, `app_discovery`, `BrowserController`, `FileController`, `AutomationStore`, `TargetResolver`, `WorkflowStore`, `WorkflowEngine`) with atomic TOML writes, strict `http`/`https` URL validation (blocking `javascript:`/`file://` schemes), protected Windows system path guards, live Chrome/Edge profile name lookup, singular/plural unified resolution, and `ToolRegistry`-gated workflow execution with live `EventBus` -> WebSocket step verification.
  - Promoted **Automation** into active navigation in the desktop app with 3 tabs (**Workflows**, **App Registry**, **Profiles, Gmail, Websites & Folders**), friendly profile dropdowns (no manual profile numbers), live profile Open Chrome/Gmail buttons, Website bookmarks, starter Placement Workspace template, and `FS-004` Windows app discovery drawer.
- **Tests Performed:**
  - Full quality suite: `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (82 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` (backend unit + integration): **159 passed** (**91% coverage** across `infinity`, including `test_target_resolver.py`, `test_placement_workflow_e2e.py`, `test_sidecar_e2e.py`, and real-model CUDA `test_voice_roundtrip.py`)
  - Frontend: `tsc --noEmit` Passed (0 errors); `vitest run` **5 passed** (2 test files); `vite build` Passed (3.79 s)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (0 warnings)
- **Current Status:** Completed (ready for interactive re-test and PR on `feature/phase3-desktop-automation`)

---

## CHANGE-007 — Add Resume-Ready & Human-Crafted Engineering Standard Rule

- **Date:** 2026-12-07
- **Feature / Modification:** Added highest-priority **Section 0 (`CRITICAL — RESUME-READY & HUMAN-CRAFTED ENGINEERING STANDARD`)** to `.agents/rules/master-project-rules.md`.
- **Reason for Change:** Ensure Infinity is developed as a resume/portfolio-grade codebase whose code, UI copy, tests, documentation, and git history read like natural, interview-defensible human engineering rather than AI-generated output.
- **Files Created:** None
- **Files Modified:**
  - `.agents/rules/master-project-rules.md`
  - `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Added Section 0 at the top of `.agents/rules/master-project-rules.md` (preserving existing Sections 1–15) covering natural code style, interview defensibility, authentic desktop UI copy, direct technical writing, realistic tests/git hygiene, and a pre-completion human-crafted quality check.
- **Tests Performed:**
  - Reviewed rendered markdown diff in `.agents/rules/master-project-rules.md` and `CHANGELOG.md` (governance/documentation-only change; no runtime code modified).
- **Test Results:**
  - Passed (rule formatting, numbering, and changelog sync verified).
- **Current Status:** Completed

---

## CHANGE-008 — Phase 4: Task Management & Local-First Sync

- **Date:** 2026-12-08
- **Feature / Modification:** Implemented Phase 4 offline-first task management and optional Supabase cloud sync: SQLite + SQLAlchemy 2 + Alembic schema/migration runner (`infinity.db`, WAL mode), `TaskRepository` + `TaskService` (CRUD, priorities, categories, deadlines, time estimates, soft-delete tombstones, completion % and overdue analytics, live `tasks.updated` events), allowlisted `task_tools` + voice/text `CommandRouter` support, transactional outbox `SyncService` with `httpx` Supabase GoTrue/PostgREST client and `keyring` Windows Credential Manager token storage (`supabase/migrations/001_initial_rls.sql`), local JSON data export and confirmed task purge, REST/WebSocket API endpoints, and the desktop **Tasks** view, Home Tasks Overview card, and **Sync & Data** settings tab.
- **Reason for Change:** Deliver Phase 4 of the implementation roadmap so tasks work reliably offline in local SQLite while optionally syncing across devices via Supabase Auth + RLS with zero credential leakage.
- **Files Created:**
  - `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_tasks_and_sync.py`
  - `backend/infinity/database/__init__.py`, `models.py`, `migrations.py`, `engine.py`, `task_repository.py`, `data_transfer.py`
  - `backend/infinity/productivity/__init__.py`, `task_service.py`
  - `backend/infinity/sync/__init__.py`, `credentials.py`, `supabase_client.py`, `sync_service.py`
  - `backend/infinity/core/tools/task_tools.py`
  - `supabase/migrations/001_initial_rls.sql`
  - `backend/tests/unit/test_database_and_tasks.py`, `test_sync_service.py`, `test_tasks_api.py`
  - `desktop/src/pages/TasksPage.tsx`
  - `desktop/src/__tests__/TasksPage.test.tsx`
  - `docs/decisions/ADR-0005-sqlite-and-outbox-sync.md`
- **Files Modified:**
  - `backend/pyproject.toml`, `backend/infinity/__init__.py` (bumped to `0.5.0`; added runtime `httpx`, `sqlalchemy`, `alembic`, `keyring`)
  - `backend/infinity_sidecar.spec` (bundled `alembic.ini`, `alembic/`, `sqlalchemy.dialects.sqlite`, `keyring.backends.Windows`)
  - `backend/infinity/config/settings.py` (added `db_file`, `resolved_db_file`, `SyncSettings`)
  - `backend/infinity/core/events.py` (added `TASKS_UPDATED`, `SYNC_STATUS_CHANGED`)
  - `backend/infinity/core/command_router.py`, `assistant.py`, `bootstrap.py`
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py` (added task CRUD/complete/reopen, sync status/login/logout/now, data export/purge endpoints, and WebSocket `tasks_summary`/`sync_status` snapshot)
  - `desktop/package.json`, `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/tauri.conf.json` (bumped to `0.5.0`)
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `components/layout/AppShell.tsx`, `App.tsx`, `pages/HomePage.tsx`, `pages/SettingsPage.tsx`, `__tests__/App.test.tsx`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Built local-first SQLite task persistence (`%LOCALAPPDATA%\Infinity\infinity.db`) driven by Alembic migrations (working both in dev and bundled inside PyInstaller `sys._MEIPASS`), transactional outbox coalescing (`sync_outbox`), exponential backoff recovery (`30s`–`900s`), and last-write-wins remote pull reconciliation.
  - Added optional Supabase Auth + PostgREST client (`httpx`, TLS URL validation, per-user RLS SQL migration, Windows Credential Manager token storage via `keyring`), JSON export (credentials scrubbed), and two-step confirmed local task purge.
  - Promoted **Tasks** to active desktop navigation (`TasksPage.tsx`), added **Tasks Overview** to `HomePage.tsx`, and added the **Sync & Data** tab in `SettingsPage.tsx`.
- **Tests Performed:**
  - Full quality suite: `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
  - Packaged PyInstaller sidecar build (`.\scripts\build_sidecar.ps1`) and standalone smoke test on `desktop/src-tauri/resources/backend/infinity-backend.exe` (cold launch, Alembic migration, `/api/v1/health`, `POST /api/v1/tasks`, `GET /api/v1/tasks`, `/api/v1/shutdown`)
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (100 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` (backend unit + integration): **164 passed** (**90% coverage** across `infinity`, including `test_database_and_tasks.py`, `test_sync_service.py`, `test_tasks_api.py`, `test_sidecar_e2e.py`, and `test_voice_roundtrip.py`)
  - Frontend: `tsc --noEmit` Passed (0 errors); `vitest run` **6 passed** (3 test files); `vite build` Passed (`7.89 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (0 warnings)
  - Packaged sidecar smoke test (`infinity-backend.exe`): Passed (`INFINITY_READY` handshake, `0.5.0` health check, SQLite Alembic migration, `POST /api/v1/tasks` 201, `GET /api/v1/tasks` 200, graceful shutdown)
- **Current Status:** Completed on `feature/phase4-task-management`

---

## CHANGE-009 — Phase 5: Gemini AI & Agentic Intelligence

- **Date:** 2026-12-09
- **Feature / Modification:** Implemented Phase 5 optional Google Gemini intelligence (`google-genai` SDK) layered behind local-first deterministic command routing, with minimal grounded `ContextBuilder`, `PermissionManager` confirmation gates (`destructive` and `all` modes), `AgentOrchestrator` multi-turn planner/executor/verifier loop, `GeminiKeyStore` (`keyring` Windows Credential Manager storage), REST/WebSocket `/api/v1/ai/*` endpoints, **Settings → AI Assistant** privacy/key configuration UI, and `PendingConfirmationsBanner` approval cards on Home and Voice screens.
- **Reason for Change:** Deliver Phase 5 of the implementation roadmap so natural-language and multi-step commands compose safely over `ToolRegistry` while keeping everyday commands offline and gating destructive actions behind explicit user approval.
- **Files Created:**
  - `backend/infinity/ai/__init__.py`, `schemas.py`, `credentials.py`, `context_builder.py`, `gemini_client.py`, `permissions.py`, `orchestrator.py`
  - `backend/tests/unit/test_ai_permissions_and_context.py`, `test_ai_orchestrator.py`, `test_ai_api.py`, `test_gemini_client.py`
  - `desktop/src/components/ui/PendingConfirmationsBanner.tsx`
  - `desktop/src/__tests__/AISettingsAndConfirmation.test.tsx`
  - `docs/decisions/ADR-0006-gemini-tool-calling-and-permissions.md`
- **Files Modified:**
  - `backend/pyproject.toml`, `backend/infinity/__init__.py` (bumped to `0.6.0`; added `google-genai>=1.0,<2`)
  - `backend/infinity_sidecar.spec` (bundled `google.genai` in PyInstaller sidecar)
  - `backend/infinity/config/settings.py` (added `AISettings` with `enabled = False`, `model = "gemini-2.5-flash"`, `confirmation_mode = "destructive"`, `privacy_notice_acknowledged = False`)
  - `backend/infinity/core/tool_registry.py` (`ToolRegistry.tools()`), `events.py` (`AI_CONFIRMATION_REQUIRED`, `AI_CONFIRMATION_RESOLVED`, `AI_PLAN_COMPLETED`)
  - `backend/infinity/core/assistant.py`, `bootstrap.py` (wired `AgentOrchestrator`, text `"confirm"`/`"cancel"` resolution, and local-first fallback routing)
  - `backend/infinity/database/data_transfer.py` (scrub manual `ai.api_key` from exports), `backend/infinity/sync/credentials.py` (hardened `KeyringSecretStore` reads/deletes against Win32 credential access errors)
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py` (added `/api/v1/ai/{status,key,test,confirmations,confirmations/{id}/approve,confirmations/{id}/reject}` and `ai_status` WS snapshot)
  - `backend/tests/conftest.py`
  - `desktop/package.json`, `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/Cargo.lock`, `desktop/src-tauri/tauri.conf.json` (bumped to `0.6.0`)
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `pages/SettingsPage.tsx`, `pages/HomePage.tsx`, `pages/VoicePage.tsx`, `__tests__/App.test.tsx`
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Isolated `google-genai` inside `GoogleGenAIClient` behind `GeminiProvider`, dynamically converting `ToolRegistry.tools()` Pydantic schemas into Gemini `FunctionDeclaration` definitions.
  - Added `ContextBuilder` to ground Gemini with current local date/time, registered apps/workflows/bookmarks/profiles, and up to 20 active task summaries without sharing raw activity histories or credentials.
  - Added `PermissionManager` enforcing allowlist + Pydantic validation and pausing AI-proposed `delete_task`, `create_folder`, and `requires_confirmation=True` tools (or all tools in `"all"` mode) behind a 180 s `PendingConfirmation` queue resolvable via UI **Approve / Cancel** buttons or voice/text `"confirm"` / `"cancel"`.
  - Stored Gemini API keys strictly in Windows Credential Manager (`Infinity.Gemini`) and added privacy/free-tier disclosure acknowledgment in **Settings → AI Assistant**.
- **Tests Performed:**
  - Full quality suite: `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
  - Packaged PyInstaller sidecar build (`.\scripts\build_sidecar.ps1`) and standalone smoke test on `desktop/src-tauri/resources/backend/infinity-backend.exe` (`INFINITY_READY`, `/api/v1/health`, `/api/v1/ai/status`, `/api/v1/shutdown`)
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (111 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` (backend unit + integration): **176 passed** (**90% coverage** across `infinity`, including `test_ai_permissions_and_context.py`, `test_ai_orchestrator.py`, `test_ai_api.py`, `test_gemini_client.py`, `test_sidecar_e2e.py`, and real-model CUDA `test_voice_roundtrip.py`)
  - Frontend: `tsc --noEmit` Passed (0 errors); `vitest run` **8 passed** (4 test files); `vite build` Passed (`10.75 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (0 warnings)
  - Packaged sidecar smoke test (`infinity-backend.exe`): Passed (`INFINITY_READY`, `0.6.0` health check, `/api/v1/ai/status` 200, graceful shutdown exit `0`)
- **Current Status:** Completed on `feature/phase5-gemini-agent`

---

## CHANGE-010 — Live Gemini Model Discovery & Updated Model Defaults

- **Date:** 2026-12-09
- **Feature / Modification:** Updated the default Gemini model from deprecated `gemini-2.5-flash` to `gemini-3.6-flash`, added live Gemini model discovery (`GET /api/v1/ai/models` via `client.models.list()`), surfaced available account models and custom model ID entry in **Settings → AI Assistant**, and improved 404 model diagnostics with available model suggestions.
- **Reason for Change:** Google retired `gemini-2.5-flash`, causing `404` model-not-found errors when testing with live Gemini API keys; live model discovery prevents stale hardcoded model lists.
- **Files Created:** None
- **Files Modified:**
  - `backend/infinity/config/settings.py`, `backend/infinity/ai/__init__.py`, `schemas.py`, `gemini_client.py`, `orchestrator.py`
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py`
  - `backend/tests/unit/test_gemini_client.py`, `test_ai_orchestrator.py`, `test_ai_api.py`
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `pages/SettingsPage.tsx`, `__tests__/App.test.tsx`, `__tests__/AISettingsAndConfirmation.test.tsx`
  - `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Added `GeminiProvider.list_models()` / `GoogleGenAIClient.list_models()` filtering `generateContent`-capable Gemini models and stripping `models/` prefixes.
  - Enhanced `AgentOrchestrator.test_connection()` so 404 model errors automatically query `list_models()` and suggest available model IDs, and added **Refresh models**, a one-click mismatch switcher, and a custom model ID input in `SettingsPage.tsx`.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
- **Test Results:**
  - `ruff check`, `ruff format --check` (111 files), `pyright` (0 errors): Passed
  - `pytest`: **176 passed** (90% coverage across `infinity`)
  - Frontend: `tsc --noEmit` Passed; `vitest run` **9 passed** (4 test files); `vite build` Passed (`4.13 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy` Passed (0 warnings)
- **Current Status:** Completed on `feature/phase5-gemini-agent`

---

## CHANGE-011 — Daily Recurring Tasks & Automatic Local-Midnight Rollover

- **Date:** 2026-12-09
- **Feature / Modification:** Added daily recurring task support (`recurrence = "none" | "daily"` and local `recurrence_date`) across SQLite/Alembic, Supabase migration SQL, domain rollover logic, 60-second background midnight check, voice/Gemini tools, and Desktop UI (`TasksPage` and `HomePage`).
- **Reason for Change:** Allow users to mark everyday tasks once as `Daily` so they automatically reset back to `To Do` each new local day without manually re-creating them.
- **Files Created:**
  - `backend/alembic/versions/0002_daily_tasks.py`
  - `supabase/migrations/002_daily_tasks.sql`
- **Files Modified:**
  - `backend/infinity/database/models.py`, `task_repository.py`
  - `backend/infinity/productivity/task_service.py`
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py`
  - `backend/infinity/core/command_router.py`, `assistant.py`, `tools/task_tools.py`
  - `backend/infinity/ai/context_builder.py`
  - `backend/tests/unit/test_database_and_tasks.py`, `test_command_router.py`, `test_tasks_api.py`
  - `desktop/src/types/api.ts`, `pages/TasksPage.tsx`, `pages/HomePage.tsx`, `__tests__/TasksPage.test.tsx`
  - `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Added `recurrence` (`none` / `daily`) and local ISO `recurrence_date` (`YYYY-MM-DD`) to `TaskModel`, `TaskRecord`, sync payloads, and `0002_daily_tasks.py` / `002_daily_tasks.sql`.
  - Implemented idempotent `TaskRepository.rollover_daily_tasks()` and `TaskService.rollover_daily_tasks()` to reset `daily` tasks from earlier local dates back to `todo`, clear `completed_at`, preserve local `due_at` time-of-day on the new date, and emit `tasks.updated` over `EventBus`.
  - Added startup + 60-second background rollover check (`infinity-daily-rollover`) in `BackendRuntime`, `recurrence` filtering on `GET /api/v1/tasks`, offline voice patterns (`"add daily task ..."`, `"remind me daily to ..."`), Gemini `CreateTaskParams` / `ContextBuilder` support, and `Repeat: Once / Daily` controls, `Daily` badge, and schedule filter in `TasksPage.tsx` and `HomePage.tsx`.
- **Tests Performed:**
  - Backend: `ruff check .`, `ruff format --check .`, `pyright`, `pytest -m "not hardware and not integration" --cov=infinity --cov-report=term-missing`
  - Frontend: `npm run typecheck`, `npm test`, `npm run build`
- **Test Results:**
  - `ruff check`, `ruff format --check` (112 files), `pyright` (0 errors): Passed
  - `pytest` (unit suite): **179 passed** (3 integration tests deselected; 90% coverage across `infinity`)
  - Frontend: `tsc --noEmit` Passed; `vitest run` **9 passed** (4 test files); `vite build` Passed (`4.82 s`)
- **Current Status:** Completed on `feature/phase5-gemini-agent`

---

## CHANGE-012 — Multi-Key Gemini Pool with Sticky Failover & Compatible Model Filtering

- **Date:** 2026-12-10
- **Feature / Modification:** Replaced single-slot Gemini key storage with a labeled multi-key pool (`GeminiKeyStore`) featuring sticky active-key pinning and automatic `429`/auth failover in `AgentOrchestrator`, added **Gemini API Key Pool** management UI (`Add & Use Key`, `Use`, `Remove`, `Clear All`, masked key previews, and cooldown badges), cleared stale `_last_error` on key updates, and tightened `list_models()` filtering to compatible `generateContent` text/tool Gemini models (excluding `omni`, `audio`, `live`, `image`, `tts`, `robotics`, `computer-use`, `deep-research`, `embedding`, `imagen`, `veo`, `aqa`, `learnlm`, `nano`).
- **Reason for Change:** Support backup Gemini API keys across separate projects without extra request latency on normal calls, and remove irrelevant modality models (`omni`, audio, image, etc.) from the Settings model list.
- **Files Created:** None
- **Files Modified:**
  - `backend/infinity/ai/__init__.py`, `schemas.py`, `credentials.py`, `gemini_client.py`, `orchestrator.py`
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py`
  - `backend/tests/unit/test_ai_permissions_and_context.py`, `test_gemini_client.py`, `test_ai_orchestrator.py`, `test_ai_api.py`
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `pages/SettingsPage.tsx`, `__tests__/AISettingsAndConfirmation.test.tsx`
  - `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - `GeminiKeyStore` stores a JSON pool in Windows Credential Manager (`gemini_api_key_pool`) with automatic migration from legacy `gemini_api_key` and non-recoverable `AIKeyView` masks (`AIza...xxxx`).
  - `AgentOrchestrator._call_with_failover()` pins the active key so subsequent requests incur zero extra hops; on `429` (`60 s` cooldown) or `401`/`403` (`300 s` cooldown), it shifts `active_id` to the next available key and retries once per backup key without retrying on timeouts.
  - `filter_compatible_models()` excludes specialized non-assistant modalities (`omni`, `audio`, `live`, `image`, `tts`, `robotics`, `computer-use`, `deep-research`, `embedding`, `imagen`, `veo`, `aqa`, `learnlm`, `nano`) and requires `generateContent`.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
- **Test Results:**
  - `ruff check`, `ruff format --check` (112 files), `pyright` (0 errors): Passed
  - `pytest`: **183 passed** (90% coverage across `infinity`)
  - Frontend: `tsc --noEmit` Passed; `vitest run` **9 passed** (4 test files); `vite build` Passed (`4.15 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy` Passed (0 warnings)
- **Current Status:** Completed on `feature/phase5-gemini-agent`

---

## CHANGE-013 — Phase 6: Activity Monitoring & Chrome/Edge Native Messaging

- **Date:** 2026-12-10
- **Feature / Modification:** Implemented Phase 6 consent-first local activity monitoring: Alembic `0003_activity_monitoring` tables (`activity_sessions`, `activity_rules`), `ActivityRepository`, deterministic + user-overridable `ActivityClassifier`, `ActivityService` (consent gate, indefinite/timed pause, flicker filtering, idle cutoffs, browser vs. app deduplication, manual offline logging), event-driven `WindowsMonitor` (`SetWinEventHook`, `ApplicationFrameHost.exe` UWP child-process resolution, `GetLastInputInfo` idle & sleep-gap detection), least-privilege Chrome/Edge MV3 extension (`browser-extension/`) over a current-user-restricted Windows Named Pipe (`native_host.py`, `pipe_server.py`, `native_installer.py`), `monitoring_tools.py` + `CommandRouter` patterns + `ContextBuilder` summary grounding, `/api/v1/monitoring/*` REST & WebSocket events, **Activity** screen (`ActivityPage.tsx`), Home **Activity Today** card, Settings monitoring controls, and Windows system tray **Pause / Resume Monitoring**.
- **Reason for Change:** Deliver Phase 6 of the implementation roadmap so desktop applications, website domains, and offline activities are accurately tracked locally with explicit consent, zero keystroke/screenshot/incognito capture, and accessible UI/tray pause controls.
- **Files Created:**
  - `backend/alembic/versions/0003_activity_monitoring.py`
  - `backend/infinity/monitoring/__init__.py`, `repository.py`, `classifier.py`, `activity_service.py`, `windows_monitor.py`, `pipe_server.py`, `native_host.py`, `native_installer.py`
  - `backend/infinity/core/tools/monitoring_tools.py`
  - `backend/tests/unit/test_monitoring_repository.py`, `test_monitoring_classifier.py`, `test_activity_service.py`, `test_windows_monitor.py`, `test_native_messaging.py`, `test_monitoring_tools.py`, `test_monitoring_api.py`
  - `browser-extension/manifest.json`, `background.js`, `popup.html`, `popup.js`, `README.md`
  - `desktop/src/pages/ActivityPage.tsx`
  - `desktop/src/__tests__/ActivityPage.test.tsx`
  - `docs/decisions/ADR-0007-activity-monitoring-and-native-messaging.md`
- **Files Modified:**
  - `backend/pyproject.toml`, `backend/infinity/__init__.py` (bumped to `0.7.0`)
  - `backend/infinity/config/settings.py` (added `MonitoringSettings`)
  - `backend/infinity/core/events.py`, `command_router.py`, `assistant.py`, `bootstrap.py`
  - `backend/infinity/database/models.py`, `data_transfer.py`
  - `backend/infinity/ai/context_builder.py`
  - `backend/infinity/__main__.py` (added `native-host` subcommand fast-path)
  - `backend/infinity/api/schemas.py`, `runtime.py`, `app.py` (added `/api/v1/monitoring/*` routes, `monitoring_status` WS snapshot, and OS monitor lifecycle wiring)
  - `desktop/package.json`, `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/tauri.conf.json` (bumped to `0.7.0`)
  - `desktop/src/types/api.ts`, `lib/api.ts`, `stores/appStore.ts`, `components/layout/AppShell.tsx`, `App.tsx`, `pages/HomePage.tsx`, `pages/SettingsPage.tsx`, `__tests__/App.test.tsx`, `__tests__/AISettingsAndConfirmation.test.tsx`
  - `desktop/src-tauri/src/tray.rs` (added **Pause / Resume Monitoring**)
  - `README.md`, `PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `docs/implementation-roadmap.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Used `ctypes` (`SetWinEventHook`, `EnumChildWindows`, `GetLastInputInfo`) + `psutil` for event-driven foreground tracking, UWP child PID resolution, and inactivity cutoffs without adding `pywinauto`.
  - Built a per-user SID-ACL Named Pipe (`\\.\pipe\infinity.monitoring.<sid_hash>`) bridged to `infinity native-host` and the MV3 extension (`HKCU` Chrome/Edge registration) so website tracking stays domain-only, excludes incognito, and honors Infinity's consent/pause state in real time.
  - Deduplicated browser `app` sessions against overlapping `website` sessions in `ActivityService.daily_summary()` and kept detailed activity tables strictly in local SQLite.
- **Tests Performed:**
  - Full quality suite: `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
  - Packaged PyInstaller `--onedir` build (`.\scripts\build_sidecar.ps1`) + cold smoke test on `desktop/src-tauri/resources/backend/infinity-backend.exe` (`INFINITY_READY`, `0.7.0` health check, Alembic `0003`, `/api/v1/monitoring/{status,manual,summary}`, `/api/v1/shutdown`)
- **Test Results:**
  - `ruff check`: Passed (0 errors); `ruff format --check`: Passed (129 files formatted)
  - `pyright`: Passed (0 errors, 0 warnings, 0 informations)
  - `pytest` (`-m "not hardware"`): **200 passed** in 64.72 s (**88% coverage** across `infinity`)
  - Frontend: `tsc --noEmit` Passed; `vitest run` **12 passed** (5 test files); `vite build` Passed (`7.70 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (0 warnings)
  - Packaged sidecar smoke test (`infinity-backend.exe`): Passed (`0.7.0` ready on `127.0.0.1`, `/api/v1/monitoring/status` 200, `/api/v1/monitoring/manual` 201, `/api/v1/monitoring/summary` 200, exit `0`)
- **Current Status:** Completed on `feature/phase6-activity-monitoring`

---

## CHANGE-014 — Gemini Timeout/Quota Hardening, Voice Confirmation Flow & Compound Task Routing

- **Date:** 2026-12-10
- **Feature / Modification:** Raised default Gemini `timeout_s` from `20.0` s to `45.0` s with explicit `504` diagnostics, eliminated redundant post-action Gemini synthesis calls and startup `models.list()` fetches, enabled bare voice `"Confirm."` / `"Cancel."` replies without wake words when confirmations are pending, allowed text/voice resolution when multiple confirmations are queued, and routed compound multi-step or rich task commands directly to `AgentOrchestrator` with bookmark-aware `OpenUrlTool`.
- **Reason for Change:** Prevent `504 DEADLINE_EXCEEDED` aborts on thinking-enabled Gemini models, reduce unnecessary API quota usage, unblock hands-free voice approval of queued confirmations, and ensure multi-step/rich natural-language commands are not swallowed by single-intent offline regexes.
- **Files Created:** None
- **Files Modified:**
  - `backend/infinity/config/settings.py`, `backend/infinity/api/schemas.py` (`timeout_s = 45.0`, max `120.0`)
  - `backend/infinity/ai/gemini_client.py` (`504` error handling), `orchestrator.py` (skip follow-up synthesis on action-only plans, include `get_activity_summary` in `_QUERY_TOOLS`, resolve latest pending confirmation with `is_confirmation_reply()` and `confirm all` / `cancel all`), `context_builder.py` (include bookmark URLs and folder paths)
  - `backend/infinity/core/assistant.py` (`_should_delegate_to_agent`, `is_pending_confirmation_reply`, failed-target fallback to Gemini), `bootstrap.py`, `tools/browser_tools.py` (`OpenUrlTool` bookmark resolution)
  - `backend/infinity/voice/voice_manager.py` (accept bare confirm/cancel replies in STT wake mode when a confirmation is pending)
  - `backend/tests/unit/test_gemini_client.py`, `test_ai_orchestrator.py`, `test_voice_manager.py`
  - `desktop/src/stores/appStore.ts`, `pages/SettingsPage.tsx` (lazy model discovery when opening AI Assistant tab)
  - `README.md`, `CHANGELOG.md`
- **Files Deleted:** None
- **Implementation Summary:**
  - Action-only tool plans now verify and summarize tool results directly in 1 Gemini turn instead of 2, and `appStore.initialize()` no longer calls `GET /api/v1/ai/models` on startup.
  - `Assistant._should_delegate_to_agent()` detects compound conjunction+verb patterns and rich task metadata (`priority`, `due`, `for <N> minutes/hours`) while keeping simple single tasks like `"add task buy milk and eggs"` offline.
  - `VoiceManager._process_stt_wake_frame()` accepts bare confirmation replies when `Assistant.is_pending_confirmation_reply()` is true.
- **Tests Performed:**
  - `.\scripts\check.ps1` (`ruff check`, `ruff format --check`, `pyright`, `pytest -m "not hardware" --cov=infinity`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo clippy --all-targets -- -D warnings`)
- **Test Results:**
  - `ruff check`, `ruff format --check` (`129` files), `pyright` (`0` errors): Passed
  - `pytest` (`-m "not hardware"`): **203 passed** (`88%` coverage across `infinity`)
  - Frontend: `tsc --noEmit` Passed; `vitest run` **12 passed** (`5` test files); `vite build` Passed (`7.55 s`)
  - Rust: `cargo test` **2 passed**; `cargo clippy --all-targets -- -D warnings` Passed (`0` warnings)
- **Current Status:** Completed on `feature/phase6-activity-monitoring`
