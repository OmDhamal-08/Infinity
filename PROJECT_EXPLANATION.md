# Infinity — Project Explanation

> **Canonical Project Knowledge Document**
> Last updated: 2026-12-10 (Phase 6 — Activity Monitoring, `CHANGE-013`)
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
| **Backend Configuration & Path Resolution** | Loads typed runtime settings (including nested `[voice]` and `[desktop]` sections) with deterministic precedence (`init > env > .env > config.toml > defaults`), atomic TOML config persistence (`writer.py`), and Windows `%APPDATA%\Infinity` / `%LOCALAPPDATA%\Infinity` path resolution. | `backend/infinity/config/paths.py`, `backend/infinity/config/settings.py`, `backend/infinity/config/writer.py` | **Implemented & Tested** (Phases 0–2) |
| **Structured Rotating Logging** | Configures idempotent rotating file logging (`infinity.log`, 5 MB x 5) and optional console output while enforcing privacy (no transcripts at INFO). | `backend/infinity/utils/logging.py` | **Implemented & Tested** (Phase 0) |
| **Backend CLI Entrypoint** | Provides `python -m infinity info`, `devices`, `models status|download`, `text [--speak]`, `voice [--device] [--verbose] [--ptt]`, `mic-test [--device] [--seconds]`, `serve [--host] [--port] [--token-stdin] [--no-console-log]`, and `--version`. | `backend/infinity/__main__.py` | **Implemented & Tested** (Phases 0–2) |
| **Voice Assistant Pipeline** | Local `"Hey Infinity"` / `"Infinity"` wake activation via Silero VAD ONNX + `faster-whisper` keyword gating (`wake_word_engine = "stt"`, supporting inline commands and wake-then-command follow-ups), optional custom `openWakeWord` ONNX support (`hey_infinity.onnx`) with rolling `480 ms` pre-wake preroll, Push-to-Talk (`--ptt`), native-rate mic resampling fallback, Silero VAD ONNX endpointing with trailing-silence trimming, `faster-whisper` STT (NVIDIA CUDA `large-v3-turbo` `float16` auto-detect + CPU `base.en` `int8` fallback, gain normalization, dynamic vocabulary `initial_prompt`), Piper neural TTS (with Windows SAPI fallback), wake chime, and self-trigger suppression. | `backend/infinity/voice/*` | **Implemented & Tested** (automated unit + integration suite verified) |
| **Deterministic Command Router & Tool Registry** | Local rule-based command parsing with filler stripping, natural phrasing variants (`open/launch/start/run/bring up/switch to <app>`, time, date, help, pause/mute, shutdown), and allowlisted `ToolRegistry` seam shared with future Gemini integration. | `backend/infinity/core/*` | **Implemented & Tested** (Phase 1) |
| **Basic Desktop Automation (App Registry & Launcher)** | Packaged `default_apps.toml` + user `%APPDATA%\Infinity\apps.toml` (exe/AUMID/URI), exact + compact + token + fuzzy name resolution, non-shell `subprocess.Popen` launching, and process verification. | `backend/infinity/automation/*` | **Implemented & Tested** (Phase 1) |
| **Desktop Application (Tauri 2 + React + FastAPI Sidecar)** | Solid-color dark-first (plus Light theme) desktop UI, Standby-by-default launch (`auto_start_voice = false`), authenticated loopback FastAPI + WebSocket bridge (`127.0.0.1:0`, stdin bearer token, `Host` header & Tauri CORS validation), Windows Job Object sidecar cleanup, system tray, single-instance lock, Windows autostart, Settings UI with microphone calibration (`FS-003`), native OS notifications + interactive nudge window, and PyInstaller `--onedir` sidecar build. | `desktop/*`, `backend/infinity/api/*`, `backend/infinity/config/writer.py`, `backend/infinity_sidecar.spec` | **Implemented & Tested** (Phase 2) |
| **Advanced Desktop Automation & Workflows** | Atomic `apps.toml` CRUD UI + on-demand Windows Start Menu/Store app discovery (`FS-004`), Chrome/Edge `--profile-directory` discovery & launching, Gmail account shortcuts (`mail/u/N`), safe non-destructive file/folder ops & bookmarks (`automation.toml`), and declarative multi-step verified workflows (`workflows.toml`, starter Placement Workspace template, live WebSocket step verification, and voice/text triggering). | `backend/infinity/automation/*`, `backend/infinity/core/tools/*`, `desktop/src/pages/AutomationPage.tsx` | **Implemented & Tested** (Phase 3) |
| **Task Management & Local-First Sync** | SQLite + SQLAlchemy 2 + Alembic local task CRUD (`todo`, `in_progress`, `done`, priorities, categories, deadlines, time estimates, optional daily recurrence with automatic local-midnight rollover), soft-delete tombstones, completion % & overdue summary metrics, voice/text commands, JSON export & confirmed local purge, and optional Supabase Auth + RLS outbox sync (`keyring` token storage). | `backend/infinity/database/*`, `backend/infinity/productivity/task_service.py`, `backend/infinity/sync/*`, `backend/alembic/*`, `supabase/migrations/*`, `desktop/src/pages/TasksPage.tsx` | **Implemented & Tested** (Phase 4 + `CHANGE-011`) |
| **Gemini AI & Agentic Intelligence** | Optional `google-genai` SDK integration (`gemini-3.6-flash` default, live `GET /api/v1/ai/models` filtering compatible text/tool Gemini models) layered behind deterministic offline routing, multi-key Windows Credential Manager pool with sticky `429`/auth failover, `ContextBuilder` minimal grounding, and `PermissionManager` confirmation gates (`Approve`/`Cancel` UI banner or voice/text `"confirm"`/`"cancel"`). | `backend/infinity/ai/*`, `backend/infinity/core/assistant.py`, `desktop/src/components/ui/PendingConfirmationsBanner.tsx`, `desktop/src/pages/SettingsPage.tsx` | **Implemented & Tested** (Phase 5) |
| **Activity Monitoring (Apps, Websites, Manual)** | Event-driven Windows foreground app tracking (`SetWinEventHook`), idle detection (`GetLastInputInfo`), UWP `ApplicationFrameHost.exe` child-process resolution, deterministic + user-overridable classifier, optional Chrome/Edge MV3 Native Messaging extension over per-user Windows Named Pipe, manual offline activity logging, and UI/tray pause controls. | `backend/infinity/monitoring/*`, `backend/infinity/core/tools/monitoring_tools.py`, `browser-extension/*`, `desktop/src/pages/ActivityPage.tsx`, `desktop/src-tauri/src/tray.rs` | **Implemented & Tested** (Phase 6) |
| **Balanced Focus Manager** | Context-aware distraction detection considering pending tasks, remaining day time, breaks, cooldowns, and "intentional" overrides; focus sessions and productivity reports. | `backend/infinity/productivity/*` | **Planned** (Phase 7) |
| **Sleep & Wellness Manager** | Bedtime/wake-up reminders, manually reported sleep logging, schedule consistency, late-night laptop reminders, and screen-break reminders (no physiological sleep-stage claims). | `backend/infinity/wellness/*` | **Planned** (Phase 8) |

---

## 4. Complete Technology Stack

### Currently Installed (Phases 0–5)
| Technology | Purpose | Why Selected | Status |
|---|---|---|---|
| **Python 3.11** | Primary backend language | Strong AI/audio/Windows ecosystem; 3.11 offers broad Windows wheel support and improved performance over 3.10. | **Active** |
| **Pydantic v2 + pydantic-settings + tomli-w** | Data validation, typed config & atomic TOML persistence | Strict runtime validation, nested `[voice]`/`[desktop]` TOML + env (`INFINITY_VOICE__*`) + `.env` precedence, and safe atomic config saving. | **Active** |
| **FastAPI + Uvicorn + WebSockets** | Authenticated local loopback bridge | High-performance async HTTP + WebSocket API bound strictly to `127.0.0.1:0` with bearer auth, `Host` validation, and strict Tauri CORS. | **Active** |
| **Tauri 2 (Rust) + Win32 Job Objects (`windows-sys`)** | Lightweight Windows desktop shell | Native WebView2 windowing, single-instance, system tray, autostart, notifications, interactive nudge window, and orphan-proof sidecar lifecycle. | **Active** |
| **React 19 + TypeScript + Vite + Tailwind CSS v4 + `motion` + Zustand + Lucide React** | Desktop UI presentation layer | Strict TypeScript UI with offline-bundled IBM Plex Sans font, solid-color dark/light design tokens, and thin client store. | **Active** |
| **PyInstaller (`--onedir`)** | Standalone Python sidecar bundling | Packages `infinity-backend.exe` + `_internal/` into Tauri `resources/backend/` without `--onefile` AV false positives or temp extraction delays. | **Active** |
| **sounddevice + numpy** | Microphone capture & audio resampling | Low-overhead 16 kHz mono int16 80 ms frame streaming and lightweight linear resampling. | **Active** |
| **Silero VAD + openWakeWord (`onnxruntime` CPU)** | Local VAD endpointing & optional custom wake-word ONNX | `silero_vad.onnx` runs at low CPU overhead without PyTorch; optional `openWakeWord` ONNX engine supports a custom-trained `hey_infinity.onnx` model (`FS-001`). | **Active** |
| **faster-whisper + ctranslate2 (+ optional `[gpu]` NVIDIA wheels)** | Local speech-to-text | Auto-detects NVIDIA GPU (`large-v3-turbo`, `float16`, ~445 ms median latency) via pip-bundled `nvidia-cublas-cu12`/`nvidia-cudnn-cu12` with automatic CPU `int8` (`base.en`) fallback, audio gain normalization, and dynamic vocabulary `initial_prompt`. | **Active** |
| **piper-tts + pywin32 (SAPI fallback)** | Local text-to-speech & Windows APIs | High-quality neural voice (`en_GB-alan-medium`) isolated behind `TextToSpeech` protocol with automatic SAPI failover. | **Active** |
| **psutil** | Process verification & benchmarking | Verifies launched Windows executables and tracks backend RSS memory. | **Active** |
| **SQLite + SQLAlchemy 2 + Alembic (`infinity.db`)** | Embedded local relational DB & schema migrations | ACID local-first storage for tasks, transactional sync outbox, and local-only activity monitoring tables (`activity_sessions`, `activity_rules`) with WAL journaling and bundled PyInstaller migrations (`ADR-0005`, `ADR-0007`). | **Active** |
| **Win32 `ctypes` + `psutil` + Chrome/Edge MV3 Extension** | Event-driven foreground, idle & browser domain monitoring | Captures `SetWinEventHook` foreground transitions, `GetLastInputInfo` idle time, and UWP child PIDs without `pywinauto` COM bloat, paired with a least-privilege MV3 extension over per-user Named Pipe (`ADR-0007`). | **Active** |
| **httpx + keyring (+ optional Supabase Auth/RLS)** | Cloud sync HTTP client & credential storage | Direct GoTrue/PostgREST client over TLS without heavy SDK bloat; stores OAuth tokens and Gemini API keys in Windows Credential Manager via `keyring`. | **Active** |
| **google-genai** | Optional Gemini AI function calling | Official Google Gen AI SDK (`gemini-2.5-flash` default) behind a mockable `GeminiProvider` protocol mapped onto allowlisted `ToolRegistry` schemas. | **Active** |
| **Pytest + pytest-cov + Ruff + Pyright + Vitest + Cargo Clippy** | Cross-stack quality toolchain | Automated backend unit/integration tests, linting/formatting, static type checking, frontend unit tests, and Rust tests/lints. | **Active** |

### Planned Remaining Stack (Phases 7–10)
| Layer | Technologies | Notes / Validated Refinements |
|---|---|---|
| **Analytics & Scheduling (Phases 7–8)** | Recharts, APScheduler | Local productivity visualizations and background wellness schedules. |

---

## 5. Complete System Workflow

### Current Phase 1 Workflow (Implemented)
```text
CLI invocation (python -m infinity voice | mic-test | text | info | devices | models)
  -> Load Settings (init > env > .env > config.toml > defaults)
  -> Ensure %LOCALAPPDATA%\Infinity\{logs,models} and configure rotating logger
  -> Voice mode (`"Hey Infinity"` STT wake mode, optional `openWakeWord` ONNX, or `--ptt` Push-to-Talk):
       MicrophoneStream (16 kHz mono int16, 80 ms frames, native-rate resampling fallback)
         -> SpeechEndpointer (Silero VAD ONNX, 160 ms start / 750 ms silence end, trailing silence trimmed)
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

### Phase 2: Desktop Application & Local Authenticated Sidecar Bridge (Implemented)
- **Trigger:** Launching the Tauri 2 desktop app (`.\scripts\dev_desktop.ps1` or packaged binary).
- **Processing Steps:** Rust enforces single-instance lock -> creates Windows system tray -> generates 32-byte hex bearer token (`OsRng`) -> spawns Python sidecar (`infinity serve --host 127.0.0.1 --port 0 --token-stdin --no-console-log`, attached to a Windows `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` Job Object) -> writes token via stdin -> parses `INFINITY_READY {"host", "port"}` -> verifies `GET /api/v1/health` -> React requests connection details via Tauri IPC (`get_backend_connection`), loads initial status/settings/apps/devices, and opens WebSocket `/api/v1/events` with first-message token auth.
- **Voice Standby Default:** Voice pipeline starts in `standby` (`desktop.auto_start_voice = false`) so desktop startup stays light and fast; users click **Start voice** (or opt into auto-start in Settings) to load local STT/VAD/TTS on a background worker thread without blocking the UI.
- **Notifications & Interactive Nudges:** Standard alerts use native Windows notifications (`tauri-plugin-notification`); interactive action-button nudges open Infinity's hidden borderless always-on-top `nudge` window bottom-right above the taskbar and forward clicked action IDs back to the main window.
- **Shutdown:** Quitting from the tray (or closing when minimize-to-tray is disabled) calls `POST /api/v1/shutdown`, waits for graceful exit, and closes the Job Object so no orphan sidecar process can survive.

### Phase 3: Extended Desktop Automation & Multi-Step Verified Workflows (Implemented)
- **Trigger:** Clicking **Run** in Desktop UI -> Automation -> Workflows, clicking Launch/Open on an app, live Chrome/Edge profile, website bookmark, Gmail alias, or folder bookmark, or saying/typing natural commands such as `"open completed projects"`, `"open professional email"`, `"open personal"`, `"open leetcode"`, or `"run placement workspace"`.
- **Unified Smart Target Resolution:** Generic `"open <target>"` commands pass through `TargetResolver`, which checks registered apps, saved folder bookmarks (plus built-in Windows folders), website bookmarks, saved Gmail shortcuts, live Chrome/Edge profiles (read dynamically from `Local State` by friendly name/email — never hardcoded, so renaming a profile in Chrome updates automatically), and workflows with singular/plural and fuzzy matching. Explicit keywords (`folder`, `app`, `email`/`gmail`/`mail`/`inbox`, `profile`/`chrome`/`edge`, `website`/`site`, `workflow`) narrow resolution immediately, and exact cross-type collisions ask the user to disambiguate cleanly.
- **Processing Steps:** Resolved actions and `/api/v1/workflows/{id}/run` invoke tools strictly through `ToolRegistry` -> controllers validate URLs (`http`/`https` only), non-system paths, and launch targets without `shell=True` -> each workflow step verifies execution (`psutil` / exit-code / path existence), emits `workflow.step_completed` over `EventBus` -> WebSocket `/api/v1/events`, and returns a per-step `WorkflowRunResult`.
- **App Registry & Discovery (`FS-004`):** Users can add/override/toggle/remove entries in `%APPDATA%\Infinity\apps.toml` with live hot-reloading, or click **Scan Installed Windows Apps** to inspect Start Menu `.lnk` shortcuts and Store AUMIDs and import them in one click.

---

## 7. AI and Voice Architecture

- **Local Voice Pipeline (Implemented in Phase 1):**
  - **Capture:** `sounddevice` 16 kHz mono int16, 80 ms frames (1280 samples), bounded drop-oldest queue, automatic native-rate fallback (e.g., WASAPI 48 kHz resampled to 16 kHz), and RMS/peak diagnostics (`mic-test`).
  - **Wake Activation / PTT:** Default `wake_word_engine = "stt"` uses Silero VAD ONNX + `faster-whisper` keyword gating (`"Hey Infinity"`, `"Infinity"`, `"OK Infinity"`, `"Hi Infinity"`) supporting both inline commands and wake-only chime + follow-up capture. Optional `wake_word_engine = "openwakeword"` supports a custom `hey_infinity.onnx` model (`threshold=0.5`, `2.0 s` refractory window, `480 ms` preroll), and `--ptt` provides Push-to-Talk mode.
  - **VAD Endpointing:** `openwakeword.vad.VAD` (`silero_vad.onnx`, `frame_size=640`) inside frame-counted `SpeechEndpointer` (`threshold=0.45`, `160 ms` start, `750 ms` silence end, trailing silence trimmed to `160 ms`).
  - **STT:** `faster-whisper` with NVIDIA CUDA auto-detection (`large-v3-turbo`, `float16` via pip-bundled `nvidia-cublas-cu12` / `nvidia-cudnn-cu12`), automatic CPU `int8` (`base.en`) fallback, gentle audio gain normalization, dynamic app/command `initial_prompt`, and configurable confidence thresholds (`-1.2` / `0.75`). All audio stays in memory—no temporary audio files are written.
  - **TTS:** `PiperTTS` (`en_GB-alan-medium`) wrapped in `FallbackTTS` with Windows `SapiTTS` (`pywin32`).
- **Hybrid AI Routing (Implemented in Phase 5):** Deterministic local commands run offline via `CommandRouter` without Gemini. Natural-language, multi-step, or unmatched requests route to `AgentOrchestrator` (when enabled and privacy notice acknowledged), which uses `google-genai` function calling mapped strictly onto `ToolRegistry`, `PermissionManager` confirmation gates, and `ContextBuilder` minimal local context.
- **Privacy & Free-Tier Notice:** Raw microphone audio never leaves the machine; transcripts are only logged at `DEBUG` level. Settings -> AI Assistant clearly discloses that Google's Gemini API free tier may use submitted prompts to improve Google products, and raw activity histories and credentials are never sent.

---

## 8. Windows Integration

- **Implemented (Phases 0–6):**
  - Per-user config under `%APPDATA%\Infinity` (`config.toml`, `apps.toml`) and local runtime data/models/logs under `%LOCALAPPDATA%\Infinity`.
  - Non-shell process launching via `subprocess.Popen([path, *args], creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)`, URI launching via `os.startfile`, and Store app launching via `explorer.exe shell:AppsFolder\<AUMID>`.
  - Launch verification via `proc.wait(timeout=1.0)` + `psutil` process check, with `verify="none"` for `explorer.exe` (which returns exit code 1 even on success).
  - Pip-installed NVIDIA DLL discovery (`cuda_support.register_nvidia_dll_dirs()`) using `os.add_dll_directory` and `PATH` injection.
  - Tauri 2 Windows shell with single-instance lock, system tray menu, minimize-to-tray, Windows user startup (`tauri-plugin-autostart`), `CREATE_NO_WINDOW` sidecar spawning attached to a Win32 Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`), native OS notifications, and borderless always-on-top nudge window.
  - Chrome/Edge `--profile-directory` launching, event-driven foreground tracking (`SetWinEventHook`), idle detection (`GetLastInputInfo`, no keystroke capture), UWP `ApplicationFrameHost.exe` child-process resolution without administrator privileges, and Chrome/Edge MV3 Native Messaging over a current-user-restricted Windows Named Pipe (`HKCU` manifest registration).

---

## 9. Focus Management System

*(Planned for Phases 6 and 7 — not yet implemented.)*

- **Monitoring Style:** Balanced (applications, website domains via optional MV3 extension, and manually logged offline activities).
- **Decision Factors:** Activity category, duration, user thresholds, planned breaks, task completion %, pending task load vs. remaining daily time (derived from a configurable day-end time), active focus session state, and notification cooldowns.
- **Non-Punitive Design:** Supports "Start Focus Mode", "Remind in 15 min", and "This is intentional" actions; never blocks apps automatically in Balanced mode.

---

## 10. Data and Storage Architecture

- **Implemented (Phases 0, 4):** File-based TOML configuration (`%APPDATA%\Infinity\{config,apps,automation,workflows}.toml`), rotating log files (`%LOCALAPPDATA%\Infinity\logs\infinity.log`), and local SQLite (`%LOCALAPPDATA%\Infinity\infinity.db` with WAL journaling and Alembic migrations) for offline-first task CRUD, daily recurring task rollover, soft-delete tombstones, `sync_outbox` queue, `sync_state` cursors, local JSON export, and confirmed task purge.
- **Optional Supabase Cloud Sync (Implemented in Phase 4):** Per-user task synchronization over HTTPS/PostgREST protected by Supabase Auth + Row Level Security (`supabase/migrations/001_initial_rls.sql`, `002_daily_tasks.sql`), with OAuth tokens stored exclusively in Windows Credential Manager via `keyring` and outbox retry recovery after offline edits. Detailed activity histories (Phase 6+) stay local by default.

---

## 11. Application Interface

Implemented in Phase 2 (`desktop/src/`):

- **Design System:** Restrained solid-color desktop palette (dark charcoal `#141518` / `#1B1D22` / `#23262D` default + light `#F5F6F8` / `#FFFFFF` theme, calm slate-cobalt `#4A78B8` accent, 1 px borders, offline-bundled IBM Plex Sans font, zero neon/glows/decorative gradients).
- **Implemented Screens & Chrome:**
  - **Persistent Status Bar & Left Sidebar:** Live sidecar + WebSocket indicator, live voice state badge, quick Start/Pause/Resume/Push-to-Talk buttons, and navigation across active Phase 2–6 screens (**Home**, **Voice Assistant**, **Automation**, **Tasks**, **Activity**, **Settings**) plus clearly labeled upcoming roadmap views (**Focus Manager**, **Analytics**, **Sleep & Wellness**).
  - **Home (`HomePage.tsx`):** Quick text command bar (with optional TTS speak toggle), runtime snapshot cards (STT model/device, wake/TTS engines, local model readiness), real session activity feed, **Tasks Overview** summary card with quick complete actions, **Activity Today** snapshot card, and one-click Quick-Launch Apps from `AppRegistry`.
  - **Voice Assistant (`VoicePage.tsx`):** Minimal `motion` status indicator (respecting `prefers-reduced-motion`), Start/Stop/Pause/Resume/Push-to-Talk controls, live in-memory transcription feed with confidence metrics, and voice command reply history.
  - **Automation (`AutomationPage.tsx`):** Three tabs for **Workflows** (live per-step WebSocket progress, starter Placement Workspace template, custom builder), **App Registry** (CRUD + `FS-004` discovery), and **Profiles, Gmail, Websites & Folders** (live detected browser profiles and one-click launches).
  - **Tasks (`TasksPage.tsx`):** Offline-first SQLite task board with priority/category/deadline/estimate controls, `Once`/`Daily` recurrence scheduling with automatic local-midnight reset, inline editing, completion progress bar, search, and status/schedule filters synced live via WebSocket.
  - **Activity (`ActivityPage.tsx`):** Explicit consent gate, live foreground app & browser extension status cards, pause/timed-pause/resume controls, daily category breakdown, Top Apps / Top Domains lists, 1-click app/domain category overrides, offline manual activity logging, and Chrome/Edge MV3 Native Messaging setup drawer.
  - **Settings (`SettingsPage.tsx`):** Tabbed `config.toml`-persisted preferences for **Voice & Audio** (microphone selector, interactive 3-second Mic & STT Test `FS-003`, wake engine, STT device, TTS engine, VAD threshold/silence sliders, chime & gain toggles), **AI Assistant** (privacy & free-tier notice acknowledgement, Gemini routing toggle, model & confirmation policy selectors, Windows Credential Manager API key save/test/delete), **Desktop & Notifications** (theme, auto-start voice toggle, minimize-to-tray, Windows autostart, Activity Monitoring idle threshold & local window-title privacy toggle, OS notification & interactive nudge testers), **Sync & Data** (optional Supabase project URL/anon key, Windows Credential Manager auth sign-in/out, Sync Now, JSON export, confirmed local task & activity history purge), and **Models & Diagnostics** (model status/download and local paths).
  - **AI Confirmation Banner (`PendingConfirmationsBanner.tsx`):** Solid-color prompt displayed on Home and Voice Assistant screens whenever an AI-proposed destructive or sensitive tool call awaits user **Approve** or **Cancel** action.
  - **Interactive Nudge Window (`NudgePage.tsx`):** Hidden borderless always-on-top toast window positioned bottom-right above the Windows taskbar for clickable action buttons.
  - **Windows System Tray (`tray.rs`):** Left-click restores window; right-click menu offers Show/Hide, Pause/Resume Voice, Pause/Resume Monitoring, Push-to-Talk, and Quit Infinity.

---

## 12. Security and Privacy

- **Secrets:** Never stored in `.env`, SQLite, or config TOML files. Supabase Auth tokens (Phase 4) and user Gemini API keys (Phase 5) live in Windows Credential Manager via `keyring`; the Supabase service-role key never ships in the client.
- **Local API (Phase 2):** Bound strictly to `127.0.0.1` on a random port with a per-launch bearer token, Host header validation, and Tauri-only CORS.
- **Automation Safety:** Allowlisted `ToolRegistry`, Pydantic parameter validation, permission checks, and explicit confirmation for destructive actions. No arbitrary shell tool.
- **Privacy Defaults:** No keystroke logging, no continuous screenshots, no continuous audio recording, no transcripts logged at INFO level, transparent monitoring consent screen, and data export/deletion controls.

---

## 13. Project Folder Structure

Actual current repository structure (Phase 6):

```text
Infinity/
├── .agents/
│   └── rules/
│       └── master-project-rules.md
├── .github/
│   └── workflows/
│       ├── backend-ci.yml            # Windows CI: ruff, pyright, unit pytest
│       └── desktop-ci.yml            # Windows CI: tsc, Vitest, Vite build, cargo test/clippy
├── backend/
│   ├── alembic/                      # Alembic SQLite migration environment & version scripts
│   ├── infinity/
│   │   ├── __init__.py               # Package version (0.7.0) & APP_NAME ("Infinity")
│   │   ├── __main__.py               # CLI: info, devices, models, text, voice, mic-test, serve, native-host
│   │   ├── ai/                       # Gemini client, ContextBuilder, PermissionManager, AgentOrchestrator, keyring store
│   │   ├── api/                      # FastAPI routes, WebSocket EventHub, schemas, host/bearer auth
│   │   ├── automation/               # App/browser/file controllers, target resolver, workflows
│   │   ├── config/                   # Windows paths, Settings/Sync/AISettings/MonitoringSettings, atomic TOML writer
│   │   ├── core/                     # Assistant, bootstrap, CommandRouter, EventBus, ToolRegistry
│   │   ├── database/                 # SQLAlchemy 2 models, Alembic runner, TaskRepository, export/purge
│   │   ├── monitoring/               # ActivityService, classifier, repository, Win32 monitor, Named Pipe, Native Messaging
│   │   ├── productivity/             # TaskService domain logic, summaries & EventBus notifications
│   │   ├── sync/                     # Keyring SecretStore, httpx Supabase client & outbox SyncService
│   │   ├── utils/                    # Idempotent rotating file + console logger
│   │   └── voice/                    # Local microphone, Silero VAD, faster-whisper, Piper/SAPI
│   ├── tests/
│   │   ├── conftest.py               # Isolated env fixture + REAL_MODEL_DIR capture
│   │   ├── integration/              # E2E placement workflow, sidecar startup & voice roundtrip
│   │   └── unit/                     # Unit & API test modules (monitoring, AI, database, tasks, sync, automation, voice)
│   ├── alembic.ini                   # Alembic configuration (bundled into sidecar)
│   ├── infinity_sidecar.spec         # PyInstaller --onedir build spec
│   ├── sidecar_entry.py              # PyInstaller executable entrypoint
│   └── pyproject.toml
├── browser-extension/                # Least-privilege Chrome/Edge MV3 Native Messaging extension
├── desktop/
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/               # AppShell, StatusBar
│   │   │   └── ui/                   # Solid-color Button, Card, Badge, Switch, PendingConfirmationsBanner
│   │   ├── lib/                      # Typed API client, WebSocket client, Tauri IPC wrapper
│   │   ├── pages/                    # Home, Voice, Automation, Tasks, Activity, Settings, Nudge, Placeholder
│   │   ├── stores/                   # Zustand appStore
│   │   ├── types/                    # TypeScript API/WS contracts
│   │   ├── __tests__/                # Vitest component, store & API client tests
│   │   ├── App.tsx, main.tsx, index.css
│   ├── src-tauri/
│   │   ├── capabilities/default.json
│   │   ├── icons/                    # Generated Infinity PNG & multi-res ICO assets
│   │   ├── resources/backend/        # Target directory for PyInstaller --onedir sidecar bundle
│   │   ├── src/
│   │   │   ├── lib.rs, main.rs       # Tauri 2 app setup, plugins & IPC commands
│   │   │   ├── sidecar.rs            # Token gen, sidecar spawn, Win32 Job Object & health check
│   │   │   ├── tray.rs               # Windows system tray menu & actions
│   │   │   └── nudge.rs              # Bottom-right interactive nudge window controller
│   │   ├── Cargo.toml, build.rs, tauri.conf.json
│   └── package.json, tsconfig.json, vite.config.ts, vitest.config.ts
├── docs/
│   ├── decisions/
│   │   ├── ADR-0001-technology-stack.md
│   │   ├── ADR-0002-voice-pipeline-and-gpu.md
│   │   ├── ADR-0003-desktop-bridge-and-sidecar.md
│   │   ├── ADR-0004-desktop-automation-and-workflows.md
│   │   ├── ADR-0005-sqlite-and-outbox-sync.md
│   │   ├── ADR-0006-gemini-tool-calling-and-permissions.md
│   │   └── ADR-0007-activity-monitoring-and-native-messaging.md
│   ├── development-standards.md
│   ├── implementation-roadmap.md
│   └── security.md
├── scripts/
│   ├── benchmark_voice.py            # Wake-word CPU, STT latency & RSS benchmark
│   ├── build_sidecar.ps1             # Builds PyInstaller --onedir sidecar into Tauri resources
│   ├── check.ps1                     # Runs backend, frontend, and Rust quality checks
│   ├── dev_desktop.ps1               # Launches Tauri 2 desktop app with Python venv sidecar
│   ├── run_dev.ps1                   # Runs python -m infinity
│   └── setup.ps1                     # Creates Python 3.11 venv (-Gpu, -SkipModels)
├── supabase/
│   └── migrations/
│       └── 001_initial_rls.sql       # Supabase PostgreSQL tasks schema + per-user RLS policies
├── ARCHITECTURE.md, CHANGELOG.md, FUTURE_SCOPE.md, PROJECT_EXPLANATION.md, README.md
```

---

## 14. Current Project Status

- **Current Development Phase:** Phase 6 — Activity Monitoring (`CHANGE-013`) on `feature/phase6-activity-monitoring`.
- **Target Development Hardware:** 16 GB RAM, dedicated NVIDIA GPU (8 GB VRAM) — CUDA acceleration verified (`large-v3-turbo`, `float16`, < 500 ms median STT latency), with automatic CPU `int8` (`base.en`) fallback preserved for CPU-only machines. Rust (`1.100.1`) and Visual Studio Build Tools are installed under `D:\DevTools`.
- **Completed Functionality:**
  - Phase 0 foundation (`CHANGE-001`): Python 3.11 backend package (`infinity`), typed settings, Windows paths, rotating logging, CLI, developer scripts, Windows CI, and canonical documentation.
  - Phase 1 voice pipeline (`CHANGE-002`–`CHANGE-004`): Silero VAD + `faster-whisper` keyword-gated `"Hey Infinity"` / `"Infinity"` wake mode (with soft-H tolerance and stray-greeting resilience), optional custom `openWakeWord` ONNX support, `large-v3-turbo` CUDA STT, pre-wake preroll handoff, trailing-silence trimming, audio gain normalization, dynamic vocabulary `initial_prompt`, native-rate mic fallback, Push-to-Talk (`--ptt`), `--verbose` / `mic-test` diagnostics, flexible offline `CommandRouter`, compact/token `AppRegistry` resolution, and automated unit + real-model integration tests.
  - Phase 2 desktop application (`CHANGE-005`): Authenticated local FastAPI + WebSocket bridge (`127.0.0.1:0`, stdin bearer token, `Host` header & Tauri CORS checks), atomic `config.toml` writer, Standby-by-default voice lifecycle, Tauri 2 Rust shell with Windows Job Object sidecar cleanup, system tray, single-instance lock, autostart, React + TypeScript solid-color UI (Home, Voice Assistant, Settings with `FS-003` mic calibration, interactive Windows nudge window), and verified PyInstaller `--onedir` sidecar bundle.
  - Phase 3 desktop automation & workflows (`CHANGE-006`): Atomic `apps.toml` CRUD UI + live reload, on-demand Windows Start Menu/Store app discovery (`FS-004`), Chrome/Edge profile discovery & `--profile-directory` launching, Gmail `mail/u/N` shortcuts, safe file/folder operations & bookmarks (`automation.toml`), declarative multi-step verified workflows (`workflows.toml`, starter Placement Workspace template, real-time WebSocket step verification, voice/text workflow & shortcut commands), and full Automation & Workflows desktop UI (`AutomationPage.tsx`).
  - Phase 4 task management & local-first sync (`CHANGE-008`, `CHANGE-011`): Local SQLite (`infinity.db`, WAL mode) with SQLAlchemy 2 + Alembic migrations (bundled in PyInstaller sidecar), `TaskRepository` + `TaskService` (CRUD, priorities, categories, deadlines, time estimates, daily recurring tasks with automatic local-date rollover and midnight background refresh, soft-delete tombstones, completion % analytics), allowlisted `task_tools` & voice/text commands, optional Supabase Auth + RLS outbox sync (`keyring` token storage, exponential retry backoff, last-write-wins reconciliation), JSON data export & confirmed local task purge, and desktop **Tasks** view (`TasksPage.tsx`), Home Tasks Overview card, and **Sync & Data** settings tab.
  - Phase 5 Gemini & agentic intelligence (`CHANGE-009`, `CHANGE-010`, `CHANGE-012`): `google-genai` SDK integration (`gemini-3.6-flash` default, live model discovery) behind `GeminiProvider`, `ContextBuilder` minimal local catalog/task grounding, `PermissionManager` confirmation gates (`destructive` vs `all`), `AgentOrchestrator` multi-turn planner/executor/verifier with voice/text `"confirm"`/`"cancel"` resolution, `GeminiKeyStore` multi-key Windows Credential Manager pool with sticky failover, REST/WebSocket `/api/v1/ai/*` endpoints, **Settings → AI Assistant** privacy/key UI, and `PendingConfirmationsBanner` approval cards on Home and Voice pages.
  - Phase 6 activity monitoring (`CHANGE-013`): Consent-first local activity tracking (`activity_sessions`, `activity_rules` via Alembic `0003_activity_monitoring`), `WindowsMonitor` (`SetWinEventHook` foreground listener, `ApplicationFrameHost.exe` UWP child-process resolution, `GetLastInputInfo` idle detection with sleep-gap closure), `ActivityClassifier` (user overrides + `AppStore` + defaults), `ActivityService` (browser vs. app overlap deduplication, timed/indefinite pause, manual offline activity logging), Chrome/Edge MV3 extension (`browser-extension/`) over per-user Windows Named Pipe (`native_host.py`, `pipe_server.py`, `native_installer.py`), `monitoring_tools.py`, `/api/v1/monitoring/*` endpoints, **Activity** screen (`ActivityPage.tsx`), Home **Activity Today** card, Settings monitoring controls, and Windows system tray **Pause / Resume Monitoring**.
- **Work in Progress:** Phase 6 implemented and verified on `feature/phase6-activity-monitoring`.
- **Pending Functionality:** Phases 7–10 (Balanced Focus Manager, Sleep & Wellness, Advanced Agentic Capabilities, Release Packaging).
- **Known Limitations:**
  - With CUDA + cuBLAS/cuDNN + `large-v3-turbo` + Piper + Silero VAD loaded simultaneously, host process RSS is ~1 GB (plus ~1.6 GB GPU VRAM); desktop launches in Standby by default (`auto_start_voice = false`) and users can select `cpu` in Settings for lower-RAM operation.
  - Default `"Hey Infinity"` wake activation runs via Silero VAD + `faster-whisper`; training an optional dedicated `hey_infinity.onnx` model for `openWakeWord` is tracked in `FUTURE_SCOPE.md` (`FS-001`).
  - Unpacked browser extension setup requires pasting the Extension ID once in **Activity → Extension Setup** until published with a fixed store ID.
- **Next Planned Milestone:** Phase 7 — Balanced Focus Manager (deterministic distraction scoring against pending tasks, remaining daily time, planned breaks, cooldowns, timed focus sessions, and analytics charts).

---

## 15. Future Scope

- **Approved Future Requirements (Phases 3–10):** Extended Windows automation workflows, offline-first task manager with optional Supabase sync, Gemini tool-calling agent, Balanced Focus Manager, Sleep & Wellness reminders, and release installer packaging.
- **Deferred Upgrades, Suggestions & Experimental Ideas:** Tracked canonically in [FUTURE_SCOPE.md](FUTURE_SCOPE.md) (`FS-001` custom `hey_infinity.onnx` wake-word training, `FS-002` AEC/barge-in, `FS-003` UI mic calibration wizard — **Completed in `CHANGE-005`**, `FS-004` Windows app discovery, `FS-005` workflow recording, `FS-006` strict focus mode, `FS-007` adaptive scheduling, `FS-008` quantized VRAM presets).
