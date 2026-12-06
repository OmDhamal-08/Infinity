# Infinity — Project Explanation

> **Canonical Project Knowledge Document**
> Last updated: 2026-12-06 (Phase 1 — Voice Accuracy & `"Hey Infinity"` Wake Mode, `CHANGE-003`)
>
> **Naming:** The project is named **Infinity** (Python package `infinity`, CLI `infinity`, env prefix `INFINITY_`, local data under `%LOCALAPPDATA%\Infinity`, wake phrases `"Hey Infinity"` / `"Infinity"`). Training an optional dedicated `hey_infinity.onnx` model for `openWakeWord` is tracked in [FUTURE_SCOPE.md](FUTURE_SCOPE.md) (`FS-001`).

---

## 1. Project Overview

- **Project Name:** Infinity
- **Project Description:** A local-first Windows desktop personal AI assistant combining voice control, controlled desktop automation, daily task management, balanced focus and distraction monitoring, and sleep/wellness reminders.
- **Main Purpose:** Provide an integrated, context-aware desktop companion that runs quietly in the background on a Windows laptop, automates routine operations, tracks productivity transparently, and offers timely, non-intrusive guidance.
- **Vision and Long-Term Goals:** Evolve from a reliable local voice and automation tool into a context-aware personal productivity system capable of multi-step workflows, adaptive focus coaching, and optional cross-device cloud sync while keeping sensitive activity data local by default.
- **Problem Being Solved:** Existing assistants either only launch apps/answer generic questions without understanding personal workload, or rely on intrusive cloud-first screen-time trackers that count minutes without context (e.g., treating an educational YouTube tutorial the same as entertainment, or nagging regardless of task progress).
- **Target Users:** Students, developers, and knowledge workers on Windows laptops who want hands-free desktop control, structured task tracking, and balanced focus support without sacrificing privacy.
- **What Makes This Project Different:**
  1. **Local-first and privacy-respecting:** Voice wake-word detection, VAD, STT, TTS, and detailed activity logs run and stay locally on Windows.
  2. **Balanced Focus Manager:** Evaluates distractions against actual pending tasks, priorities, remaining daily time, planned breaks, and notification cooldowns rather than raw screen time.
  3. **Controlled tool-based AI:** Gemini proposes structured tool calls through an allowlisted registry and permission manager; it never executes arbitrary shell commands.

---

## 2. Project Objectives

- **Primary Objectives:**
  - Deliver a reliable, low-overhead Windows background assistant controllable by voice and a modern desktop GUI.
  - Keep core local functionality working completely offline.
- **Secondary Objectives:**
  - Build a clean, modular, portfolio-grade codebase with automated linting, static type checking, unit/integration tests, and thorough documentation.
- **Productivity Goals:**
  - Unified task tracking, focus sessions, application/website/manual activity tracking, and actionable daily/weekly summaries.
- **Automation Goals:**
  - Safe, verified launching of Windows applications, browser profiles, specific Gmail accounts, folders, files, and multi-step workspace workflows.
- **AI Integration Goals:**
  - Hybrid routing: deterministic local rules handle fast everyday commands offline; Google Gemini handles natural-language understanding, intent extraction, and multi-step planning when needed.
- **Long-Term Objectives:**
  - Optional workflow recording, adaptive schedule optimization, and a packaged Windows installer with optional Supabase sync.

---

## 3. Complete Feature List

Implementation statuses are strictly distinguished: **Planned**, **In Development**, **Implemented**, **Tested**, **Deprecated**.

| Feature | Purpose & User Interaction | Modules Involved | Current Status |
|---|---|---|---|
| **Backend Configuration & Path Resolution** | Loads typed runtime settings (including nested `[voice]` settings) with deterministic precedence (`init > env > .env > config.toml > defaults`) and resolves Windows `%APPDATA%\Infinity` and `%LOCALAPPDATA%\Infinity` paths. | `backend/infinity/config/paths.py`, `backend/infinity/config/settings.py` | **Implemented & Tested** (Phases 0–1) |
| **Structured Rotating Logging** | Configures idempotent rotating file logging (`infinity.log`, 5 MB x 5) and optional console output while enforcing privacy (no transcripts at INFO). | `backend/infinity/utils/logging.py` | **Implemented & Tested** (Phase 0) |
| **Backend CLI Entrypoint** | Provides `python -m infinity info`, `devices`, `models status|download`, `text [--speak]`, `voice [--device] [--verbose] [--ptt]`, `mic-test [--device] [--seconds]`, and `--version`. | `backend/infinity/__main__.py` | **Implemented & Tested** (Phases 0–1) |
| **Voice Assistant Pipeline** | Local `"Hey Infinity"` / `"Infinity"` wake activation via Silero VAD ONNX + `faster-whisper` keyword gating (`wake_word_engine = "stt"`, supporting inline commands and wake-then-command follow-ups), optional custom `openWakeWord` ONNX support (`hey_infinity.onnx`) with rolling `480 ms` pre-wake preroll, Push-to-Talk (`--ptt`), native-rate mic resampling fallback, Silero VAD ONNX endpointing with trailing-silence trimming, `faster-whisper` STT (NVIDIA CUDA `large-v3-turbo` `float16` auto-detect + CPU `base.en` `int8` fallback, gain normalization, dynamic vocabulary `initial_prompt`), Piper neural TTS (with Windows SAPI fallback), wake chime, and self-trigger suppression. | `backend/infinity/voice/*` | **Implemented & Tested** (automated unit + integration suite verified) |
| **Deterministic Command Router & Tool Registry** | Local rule-based command parsing with filler stripping, natural phrasing variants (`open/launch/start/run/bring up/switch to <app>`, time, date, help, pause/mute, shutdown), and allowlisted `ToolRegistry` seam shared with future Gemini integration. | `backend/infinity/core/*` | **Implemented & Tested** (Phase 1) |
| **Basic Desktop Automation (App Registry & Launcher)** | Packaged `default_apps.toml` + user `%APPDATA%\Infinity\apps.toml` (exe/AUMID/URI), exact + compact + token + fuzzy name resolution, non-shell `subprocess.Popen` launching, and process verification. | `backend/infinity/automation/*` | **Implemented & Tested** (Phase 1) |
| **Desktop Application (Tauri 2 + React)** | Modern dark-first desktop UI, system tray, native notifications, settings, and authenticated local API + WebSocket/SSE bridge to the Python sidecar. | `desktop/*`, `backend/infinity/api/*` | **Planned** (Phase 2) |
| **Advanced Desktop Automation & Workflows** | App registry UI, Chrome profiles (`--profile-directory`), Gmail account shortcuts, file/folder operations, and verified multi-step workflows. | `backend/infinity/automation/*` | **Planned** (Phase 3) |
| **Task Management & Local-First Sync** | SQLite + SQLAlchemy + Alembic task CRUD, priorities, deadlines, completion percentage, data export/delete, and optional Supabase outbox sync. | `backend/infinity/database/*`, `backend/infinity/sync/*` | **Planned** (Phase 4) |
| **Gemini AI & Agentic Intelligence** | Google Gen AI SDK integration with structured outputs, function calling onto the Tool Registry, permission manager, and confirmations for sensitive actions. | `backend/infinity/ai/*`, `backend/infinity/core/*` | **Planned** (Phase 5) |
| **Activity Monitoring (Apps, Websites, Manual)** | Event-driven Windows foreground app tracking (`SetWinEventHook`), idle detection (`GetLastInputInfo`), UWP resolution, MV3 Chrome extension, and manual offline activity logging. | `backend/infinity/monitoring/*`, `browser-extension/*` | **Planned** (Phase 6) |
| **Balanced Focus Manager** | Context-aware distraction detection considering pending tasks, remaining day time, breaks, cooldowns, and "intentional" overrides; focus sessions and productivity reports. | `backend/infinity/productivity/*` | **Planned** (Phase 7) |
| **Sleep & Wellness Manager** | Bedtime/wake-up reminders, manually reported sleep logging, schedule consistency, late-night laptop reminders, and screen-break reminders (no physiological sleep-stage claims). | `backend/infinity/wellness/*` | **Planned** (Phase 8) |

---

## 4. Complete Technology Stack

### Currently Installed (Phases 0–1)
| Technology | Purpose | Why Selected | Status |
|---|---|---|---|
| **Python 3.11** | Primary backend language | Strong AI/audio/Windows ecosystem; 3.11 offers broad Windows wheel support and improved performance over 3.10. | **Active** |
| **Pydantic v2 + pydantic-settings** | Data validation & typed configuration | Strict runtime validation, nested `[voice]` TOML + env (`INFINITY_VOICE__*`) + `.env` precedence. | **Active** |
| **sounddevice + numpy** | Microphone capture & audio resampling | Low-overhead 16 kHz mono int16 80 ms frame streaming and lightweight linear resampling. | **Active** |
| **Silero VAD + openWakeWord (`onnxruntime` CPU)** | Local VAD endpointing & optional custom wake-word ONNX | `silero_vad.onnx` runs at low CPU overhead without PyTorch; optional `openWakeWord` ONNX engine supports a custom-trained `hey_infinity.onnx` model (`FS-001`). | **Active** |
| **faster-whisper + ctranslate2 (+ optional `[gpu]` NVIDIA wheels)** | Local speech-to-text | Auto-detects NVIDIA GPU (`large-v3-turbo`, `float16`, ~445 ms median latency) via pip-bundled `nvidia-cublas-cu12`/`nvidia-cudnn-cu12` with automatic CPU `int8` (`base.en`) fallback, audio gain normalization, and dynamic vocabulary `initial_prompt`. | **Active** |
| **piper-tts + pywin32 (SAPI fallback)** | Local text-to-speech & Windows APIs | High-quality neural voice (`en_GB-alan-medium`) isolated behind `TextToSpeech` protocol with automatic SAPI failover. | **Active** |
| **psutil** | Process verification & benchmarking | Verifies launched Windows executables and tracks backend RSS memory. | **Active** |
| **Pytest + pytest-cov + Ruff + Pyright** | Quality toolchain | Automated unit/integration tests, linting/formatting, and `standard`-mode type checking. | **Active** |

### Planned Remaining Stack (Phases 2–10)
| Layer | Technologies | Notes / Validated Refinements |
|---|---|---|
| **Desktop Shell (Phase 2)** | Tauri 2, Rust, React, TypeScript, Vite, Tailwind CSS, shadcn/ui, `motion` (renamed from Framer Motion), Zustand, Recharts, Lucide React | Python backend bundled via PyInstaller `--onedir` sidecar. |
| **Backend API (Phase 2)** | FastAPI, Uvicorn | Bound to `127.0.0.1` on an ephemeral port with per-launch bearer token. |
| **Extended Windows Automation & Monitoring (Phases 3, 6)** | `pywinauto`, Chrome MV3 extension | Chrome profiles launched via `--profile-directory`; Playwright reserved for UI tests. |
| **Persistence & Sync (Phase 4)** | SQLite, SQLAlchemy 2, Alembic, Supabase PostgreSQL + Auth + RLS | Local-first; Supabase optional and requires Supabase Auth for per-user RLS. |
| **AI (Phase 5)** | Google Gemini API via `google-genai` SDK, `keyring` | User-provided API key stored in Windows Credential Manager via `keyring`. |
| **Scheduling (Phase 8)** | APScheduler | Background reminders and wellness schedules. |

---

## 5. Complete System Workflow

### Current Phase 1 Workflow (Implemented)
```text
CLI invocation (python -m infinity voice | mic-test | text | info | devices | models)
  -> Load Settings (init > env > .env > config.toml > defaults)
  -> Ensure %LOCALAPPDATA%\Infinity\{logs,models} and configure rotating logger
  -> Voice mode (`"Hey Infinity"` STT wake mode, optional `openWakeWord` ONNX, or `--ptt` Push-to-Talk):
       MicrophoneStream (16 kHz mono int16, 80 ms frames, native-rate resampling fallback)
         -> SpeechEndpointer (Silero VAD ONNX, 160 ms start / 1000 ms silence end, trailing silence trimmed)
         -> SpeechToText (gain normalization + dynamic initial_prompt + faster-whisper CUDA large-v3-turbo float16 or CPU base.en int8)
         -> extract_wake_command ("Hey Infinity" / "Infinity") -> inline command OR play_chime() + follow-up capture
         -> Assistant.handle_text() -> CommandRouter -> ToolRegistry -> AppController/SystemTools
         -> PiperTTS (or Windows SAPI fallback) -> mic.clear() + detector reset
  -> Text REPL mode:
       stdin -> Assistant.handle_text() -> stdout (optional --speak TTS)
```

### Target End-to-End Workflow (Planned, Phases 1–8)
1. **Startup & Initialization:** Windows launches the Tauri desktop shell, which starts the local Python FastAPI sidecar with an ephemeral port and per-launch bearer token.
2. **Voice Activation:** `VoiceManager` continuously reads 80 ms audio frames for `"Hey Infinity"` / `"Infinity"` wake activation (Silero VAD + `faster-whisper` keyword gate by default, optional custom `openWakeWord` ONNX, or `--ptt`), ignoring detections while speaking.
3. **Command Processing:** VAD endpoints speech -> `faster-whisper` transcribes in memory -> `CommandRouter` attempts deterministic local rules first -> falls back to Gemini intent/tool planning when enabled.
4. **Validation & Execution:** Requested tool calls pass Pydantic validation, the allowlisted `ToolRegistry`, and `PermissionManager` (prompting confirmation for destructive actions) before executing Windows automation, task updates, or focus actions.
5. **Monitoring & Intelligence:** Event-driven foreground app monitoring, idle detection, browser domain tracking, and manual logs persist to local SQLite and feed the Balanced Focus Manager and Wellness Manager.
6. **Sync & Shutdown:** Eligible summary/task records enqueue to an outbox for Supabase sync when online; shutdown cleanly stops audio streams, joins worker threads, and closes database connections.

---

## 6. Feature-Level Workflows

Detailed feature workflows will be documented here as each phase is implemented.

### Phase 1: Local Voice Command & Application Launch (Implemented)
- **Trigger:** Wake phrase `"Hey Infinity"` / `"Infinity"` detected in default STT wake mode (or optional `openWakeWord` ONNX / `--ptt`), or text entered in `infinity text`.
- **Processing Steps:** `SpeechEndpointer` (Silero VAD ONNX) captures utterance -> `SpeechToText` transcribes in-memory float32 audio -> `extract_wake_command()` verifies `"Hey Infinity"` / `"Infinity"` (if wake-only, calls `play_chime()` and opens a follow-up capture window; if inline, executes immediately) -> `CommandRouter` normalizes punctuation/wake/politeness phrases and extracts intent -> `Assistant` invokes allowlisted `ToolRegistry` (`open_application`, `get_time`, `get_date`) -> `AppController` resolves & launches target (`exe`, `uri`, or `aumid`) without `shell=True` -> `FallbackTTS` speaks result -> `mic.clear()` & detector reset prevent self-triggering.
- **Error Handling:** Missing models raise `ModelNotFoundError` (exit 3 with download instructions); microphone errors trigger exponential reconnect backoff (1–30 s); low-confidence STT speaks *"Sorry, I didn't catch that."* and returns to `IDLE`; any unexpected pipeline error logs and resets cleanly to `IDLE`.

---

## 7. AI and Voice Architecture

- **Local Voice Pipeline (Implemented in Phase 1):**
  - **Capture:** `sounddevice` 16 kHz mono int16, 80 ms frames (1280 samples), bounded drop-oldest queue, automatic native-rate fallback (e.g., WASAPI 48 kHz resampled to 16 kHz), and RMS/peak diagnostics (`mic-test`).
  - **Wake Activation / PTT:** Default `wake_word_engine = "stt"` uses Silero VAD ONNX + `faster-whisper` keyword gating (`"Hey Infinity"`, `"Infinity"`, `"OK Infinity"`, `"Hi Infinity"`) supporting both inline commands and wake-only chime + follow-up capture. Optional `wake_word_engine = "openwakeword"` supports a custom `hey_infinity.onnx` model (`threshold=0.5`, `2.0 s` refractory window, `480 ms` preroll), and `--ptt` provides Push-to-Talk mode.
  - **VAD Endpointing:** `openwakeword.vad.VAD` (`silero_vad.onnx`, `frame_size=640`) inside frame-counted `SpeechEndpointer` (`threshold=0.45`, `160 ms` start, `1000 ms` silence end, trailing silence trimmed to `160 ms`).
  - **STT:** `faster-whisper` with NVIDIA CUDA auto-detection (`large-v3-turbo`, `float16` via pip-bundled `nvidia-cublas-cu12` / `nvidia-cudnn-cu12`), automatic CPU `int8` (`base.en`) fallback, gentle audio gain normalization, dynamic app/command `initial_prompt`, and configurable confidence thresholds (`-1.2` / `0.75`). All audio stays in memory—no temporary audio files are written.
  - **TTS:** `PiperTTS` (`en_GB-alan-medium`) wrapped in `FallbackTTS` with Windows `SapiTTS` (`pywin32`).
- **Hybrid AI Routing (Planned for Phase 5):** Deterministic local commands run offline without Gemini. Complex natural-language requests will use Google Gemini structured outputs and tool calling mapped strictly onto the existing `ToolRegistry`.
- **Privacy & Free-Tier Notice:** Raw microphone audio never leaves the machine; transcripts are only logged at `DEBUG` level. When Gemini is added in Phase 5, users will be notified about free-tier data usage and raw activity histories will never be sent.

---

## 8. Windows Integration

- **Implemented (Phases 0–1):**
  - Per-user config under `%APPDATA%\Infinity` (`config.toml`, `apps.toml`) and local runtime data/models/logs under `%LOCALAPPDATA%\Infinity`.
  - Non-shell process launching via `subprocess.Popen([path, *args], creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)`, URI launching via `os.startfile`, and Store app launching via `explorer.exe shell:AppsFolder\<AUMID>`.
  - Launch verification via `proc.wait(timeout=1.0)` + `psutil` process check, with `verify="none"` for `explorer.exe` (which returns exit code 1 even on success).
  - Pip-installed NVIDIA DLL discovery (`cuda_support.register_nvidia_dll_dirs()`) using `os.add_dll_directory` and `PATH` injection.
- **Planned (Phases 2, 3, 6):** Tauri system tray & single-instance shell, Chrome profile launching (`--profile-directory`), event-driven foreground tracking (`SetWinEventHook`), idle detection (`GetLastInputInfo`, no keystroke capture), and UWP (`ApplicationFrameHost.exe`) child-process resolution without administrator privileges.

---

## 9. Focus Management System

*(Planned for Phases 6 and 7 — not yet implemented.)*

- **Monitoring Style:** Balanced (applications, website domains via optional MV3 extension, and manually logged offline activities).
- **Decision Factors:** Activity category, duration, user thresholds, planned breaks, task completion %, pending task load vs. remaining daily time (derived from a configurable day-end time), active focus session state, and notification cooldowns.
- **Non-Punitive Design:** Supports "Start Focus Mode", "Remind in 15 min", and "This is intentional" actions; never blocks apps automatically in Balanced mode.

---

## 10. Data and Storage Architecture

- **Implemented (Phase 0):** File-based TOML configuration (`%APPDATA%\Infinity\config.toml`) and rotating log files (`%LOCALAPPDATA%\Infinity\logs\infinity.log`).
- **Planned (Phase 4):**
  - **Local SQLite (`%LOCALAPPDATA%\Infinity\`):** Primary source of truth for tasks, detailed app/website/manual activity, focus sessions, wellness logs, workflows, preferences, and sync outbox queue.
  - **Optional Supabase PostgreSQL:** Cloud backup/sync for user profile, tasks, preferences, saved workflows, and high-level productivity/sleep summaries, protected by Supabase Auth and Row Level Security (RLS). Detailed activity histories stay local by default.

---

## 11. Application Interface

*(Planned for Phase 2 — not yet implemented.)*

- Dark-first Tauri 2 + React + TypeScript desktop application following solid-color, restrained professional desktop design (no neon, no glowing borders, no excessive gradients or glassmorphism).
- Planned navigation: Home, Voice Assistant, Focus Manager, Tasks, Activity Monitor, Productivity Analytics, Sleep & Wellness, Automation & Workflows, and Settings, plus a Windows system tray menu.

---

## 12. Security and Privacy

- **Secrets:** Never stored in `.env` or source code. Gemini API key and Supabase tokens will live in Windows Credential Manager via `keyring` (Phase 5).
- **Local API (Phase 2):** Bound strictly to `127.0.0.1` on a random port with a per-launch bearer token, Host header validation, and Tauri-only CORS.
- **Automation Safety:** Allowlisted `ToolRegistry`, Pydantic parameter validation, permission checks, and explicit confirmation for destructive actions. No arbitrary shell tool.
- **Privacy Defaults:** No keystroke logging, no continuous screenshots, no continuous audio recording, no transcripts logged at INFO level, transparent monitoring consent screen, and data export/deletion controls.

---

## 13. Project Folder Structure

Actual current repository structure (Phase 1):

```text
Infinity/
├── .agents/
│   └── rules/
│       └── master-project-rules.md
├── .github/
│   └── workflows/
│       └── backend-ci.yml            # Windows CI: ruff, pyright, unit pytest
├── backend/
│   ├── infinity/
│   │   ├── __init__.py               # Package version (0.2.0) & APP_NAME ("Infinity")
│   │   ├── __main__.py               # CLI: info, devices, models, text, voice, --version
│   │   ├── automation/
│   │   │   ├── app_controller.py     # Verified non-shell Win32 app launcher
│   │   │   ├── app_registry.py       # TOML registry with exact & fuzzy resolution
│   │   │   └── default_apps.toml     # Packaged Windows default applications
│   │   ├── config/
│   │   │   ├── paths.py              # Windows APPDATA/LOCALAPPDATA & config file resolution
│   │   │   └── settings.py           # Settings + nested VoiceSettings (TOML + env)
│   │   ├── core/
│   │   │   ├── assistant.py          # Transport-agnostic command orchestrator
│   │   │   ├── bootstrap.py          # Composition root wiring assistant & voice pipeline
│   │   │   ├── command_router.py     # Deterministic offline intent parser
│   │   │   ├── events.py             # Thread-safe EventBus
│   │   │   ├── intents.py            # Intent & CommandResult contracts
│   │   │   ├── tool_registry.py      # Allowlisted ToolRegistry with Pydantic validation
│   │   │   └── tools/
│   │   │       ├── app_tools.py      # OpenApplicationTool
│   │   │       └── system_tools.py   # GetTimeTool, GetDateTool
│   │   ├── utils/
│   │   │   └── logging.py            # Idempotent rotating file + console logger
│   │   └── voice/
│   │       ├── audio.py              # 16 kHz / 80 ms constants & numpy resampling
│   │       ├── chime.py              # Non-blocking wake acknowledgement tone
│   │       ├── cuda_support.py       # Pip NVIDIA CUDA/cuDNN DLL discovery
│   │       ├── microphone.py         # sounddevice 80 ms frame stream & device listing
│   │       ├── model_manager.py      # Local model downloads & status checks
│   │       ├── speech_to_text.py     # faster-whisper CUDA auto-detect + CPU fallback
│   │       ├── text_to_speech.py     # PiperTTS + SapiTTS + FallbackTTS
│   │       ├── vad.py                # SileroVad (ONNX) + frame-counted SpeechEndpointer
│   │       ├── voice_manager.py      # Voice state machine & self-trigger suppression
│   │       └── wake_word.py          # openWakeWord ONNX detector + refractory gate
│   ├── tests/
│   │   ├── conftest.py               # Isolated env fixture + REAL_MODEL_DIR capture
│   │   ├── integration/
│   │   │   └── test_voice_roundtrip.py
│   │   └── unit/                     # 18 unit test modules (83 tests)
│   └── pyproject.toml
├── docs/
│   ├── decisions/
│   │   ├── ADR-0001-technology-stack.md
│   │   └── ADR-0002-voice-pipeline-and-gpu.md
│   ├── development-standards.md
│   ├── implementation-roadmap.md
│   └── security.md
├── scripts/
│   ├── benchmark_voice.py            # Wake-word CPU, STT latency & RSS benchmark
│   ├── check.ps1                     # Runs ruff, pyright, pytest with coverage
│   ├── run_dev.ps1                   # Runs python -m infinity
│   └── setup.ps1                     # Creates Python 3.11 venv (-Gpu, -SkipModels)
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── ARCHITECTURE.md
├── CHANGELOG.md
├── FUTURE_SCOPE.md
├── PROJECT_EXPLANATION.md
└── README.md
```

---

## 14. Current Project Status

- **Current Development Phase:** Phase 1 — Voice Foundation & Listening Accuracy Upgrade (`CHANGE-001`–`CHANGE-003`) on `main`.
- **Target Development Hardware:** 16 GB RAM, dedicated NVIDIA GPU (8 GB VRAM) — CUDA acceleration verified (`large-v3-turbo`, `float16`, < 500 ms median STT latency), with automatic CPU `int8` (`base.en`) fallback preserved for CPU-only machines.
- **Completed Functionality:**
  - Phase 0 foundation (`CHANGE-001`): Python 3.11 backend package (`infinity`), typed settings, Windows paths, rotating logging, CLI, developer scripts, Windows CI, and canonical documentation.
  - Phase 1 voice pipeline (`CHANGE-002`) and accuracy / `"Hey Infinity"` wake upgrade (`CHANGE-003`): Silero VAD + `faster-whisper` keyword-gated `"Hey Infinity"` / `"Infinity"` wake mode, optional custom `openWakeWord` ONNX support, `large-v3-turbo` CUDA STT, pre-wake preroll handoff, trailing-silence trimming, audio gain normalization, dynamic vocabulary `initial_prompt`, native-rate mic fallback, Push-to-Talk (`--ptt`), `--verbose` / `mic-test` diagnostics, flexible offline `CommandRouter`, compact/token `AppRegistry` resolution, and automated unit + real-model integration tests.
- **Work in Progress:** Ready for Phase 2 planning (Desktop Application).
- **Pending Functionality:** Phases 2–10 (Tauri Desktop App, Extended Automation & Workflows, Task Management & Sync, Gemini Agentic Intelligence, Activity Monitoring, Balanced Focus Manager, Sleep & Wellness, Advanced Agentic Capabilities, Release Packaging).
- **Known Limitations:**
  - Rust/Cargo and Visual Studio C++ Build Tools are not yet installed on this machine (required before Phase 2; WebView2 `158.0.4370.61` is already installed).
  - With CUDA + cuBLAS/cuDNN + `large-v3-turbo` + Piper + Silero VAD loaded simultaneously, host process RSS is ~1 GB (plus ~1.6 GB GPU VRAM); users wanting lower memory can set `INFINITY_VOICE__STT_DEVICE=cpu`.
  - Default `"Hey Infinity"` wake activation runs via Silero VAD + `faster-whisper`; training an optional dedicated `hey_infinity.onnx` model for `openWakeWord` is tracked in `FUTURE_SCOPE.md` (`FS-001`).
- **Next Planned Milestone:** Phase 2 — Desktop Application (Tauri 2 + React + FastAPI sidecar).

---

## 15. Future Scope

- **Approved Future Requirements (Phases 1–10):** Local voice assistant, Tauri desktop UI, Windows automation workflows, offline-first task manager with optional Supabase sync, Gemini tool-calling agent, Balanced Focus Manager, and Sleep & Wellness reminders.
- **Deferred Upgrades, Suggestions & Experimental Ideas:** Tracked canonically in [FUTURE_SCOPE.md](FUTURE_SCOPE.md) (`FS-001` custom `hey_infinity.onnx` wake-word training, `FS-002` AEC/barge-in, `FS-003` UI mic calibration wizard, `FS-004` Windows app discovery, `FS-005` workflow recording, `FS-006` strict focus mode, `FS-007` adaptive scheduling, `FS-008` quantized VRAM presets).
