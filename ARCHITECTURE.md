# Infinity — Technical Architecture and Engineering Decisions

> Last updated: 2026-12-10 (Phase 6 — Activity Monitoring, `CHANGE-013`)

---

## 1. Overall Architecture

Infinity uses a modular, layered, local-first architecture that separates the desktop presentation layer, local HTTP/event bridge, assistant orchestration, voice/AI engines, desktop automation, productivity/wellness engines, and persistence.

```text
                  USER
                    |
          VOICE COMMAND / GUI
                    |
                    v
          TAURI DESKTOP APPLICATION (Rust shell)
                    |
              REACT + TYPESCRIPT FRONTEND
                    |
          LOCAL AUTHENTICATED API (127.0.0.1 + Bearer Token + WS/SSE)
                    |
                    v
              FASTAPI BACKEND (Python 3.11 sidecar)
                    |
           ASSISTANT ORCHESTRATOR
                    |
        +-----------+------------+
        |           |            |
        v           v            v
    VOICE       AI ENGINE    COMMAND ROUTER
    ENGINE      GEMINI            |
        |           |             |
        +-----------+-------------+
                    |
              TOOL REGISTRY & PERMISSION MANAGER
                    |
       +------------+-------------+
       |            |             |
       v            v             v
   AUTOMATION   PRODUCTIVITY   WELLNESS
     ENGINE       ENGINE       ENGINE
       |            |             |
       +------------+-------------+
                    |
             DATA ACCESS LAYER
                    |
            +-------+-------+
            |               |
            v               v
          SQLITE         SUPABASE
         LOCAL DB       CLOUD DB (optional)
```

### Core Architectural Boundaries
- **Frontend holds no business logic:** React renders state and dispatches user actions; all orchestration, rules, and persistence live in Python.
- **Rust stays thin:** Tauri/Rust handles the native desktop shell, window lifecycle, system tray, single-instance locking, autostart, and spawning the Python sidecar—not application logic.
- **Gemini cannot execute system commands:** Gemini only proposes structured tool calls. Every call passes Pydantic schema validation, the allowlisted `ToolRegistry`, and `PermissionManager`. No arbitrary shell tool exists.
- **Offline-first:** Local voice, automation, tasks, focus monitoring, and wellness work without internet or Supabase.
- **Independent testability:** Modules accept injected configuration/dependencies and avoid global mutable singletons or import-time side effects.

---

## 2. Technology Choices and Trade-offs

| Area | Selected | Why Selected | Alternatives Considered | Key Trade-offs |
|---|---|---|---|---|
| **Backend Language** | Python 3.11 | First-class ecosystem for local speech (`faster-whisper`, `openWakeWord`, `onnxruntime`), Win32 (`pywin32`), and Gemini SDK; ~25% faster than 3.10 with wide Windows wheels. | Python 3.10 (slower, older wheels); Rust for core logic (much higher complexity for AI/audio). | Larger packaged footprint when bundled via PyInstaller. |
| **Config & Validation** | Pydantic v2 + `pydantic-settings` | Strict typed validation, built-in `TomlConfigSettingsSource`, env and `.env` layering. | Raw `tomllib` + `dataclasses` (manual validation and precedence). | Small runtime dependency, high reliability. |
| **Desktop Shell** | Tauri 2 + React + TypeScript | Lightweight native WebView2 shell (~10–20 MB vs. Electron's ~150+ MB) with modern web UI tooling. | Electron (high RAM); PySide6/Qt (heavier styling effort, GPL/LGPL licensing nuances). | Requires Rust + MSVC Build Tools to build. |
| **Local Backend Packaging** | PyInstaller `--onedir` sidecar | Avoids antivirus false positives and slow temp-extraction startup of `--onefile`. | `--onefile` (AV issues, slow boot); Nuitka (complex C compilation with ML libs). | Sidecar directory is ~300–600 MB due to `ctranslate2`/`onnxruntime`. |
| **Local Database** | SQLite + SQLAlchemy 2 + Alembic | Zero-config embedded ACID database; reliable offline-first local storage. | JSON files (no transactions/queries); DuckDB (analytics-focused). | Requires schema migrations via Alembic. |
| **Cloud Sync (Optional)** | Supabase PostgreSQL + Auth + RLS | Managed Postgres with Row Level Security for per-user isolation. | Firebase (NoSQL mismatch); custom hosted API (ops overhead). | Per-user RLS requires Supabase Auth sign-in; service-role key never ships in the client. |
| **Voice Wake Activation** | Silero VAD ONNX + `faster-whisper` keyword gate (`"Hey Infinity"` / `"Infinity"`) + optional `openWakeWord` ONNX | Activates directly on `"Hey Infinity"` / `"Infinity"` with high accuracy and zero training overhead; supports both inline commands and wake-then-command follow-ups. | Porcupine (commercial key/tier); training custom `openWakeWord` CNN upfront. | Custom `hey_infinity.onnx` for ultra-low-power noisy-room wake gating is tracked in `FS-001`. |
| **Voice Activity Detection** | Silero VAD via ONNX (`onnxruntime`) | Accurate speech endpointing while sharing `onnxruntime` already used by `openWakeWord`/`faster-whisper`. | Official `silero-vad` pip package (pulls ~1 GB PyTorch). | Requires bundling/downloading the small Silero ONNX model. |
| **Speech-to-Text** | `faster-whisper` (`large-v3-turbo` CUDA `float16` / `base.en` CPU `int8`) | Fast CTranslate2 inference with high accent/command accuracy on CUDA and lightweight CPU fallback; in-memory float32 input with gain normalization and vocabulary prompting. | Cloud STT (privacy/cost/offline failure); OpenAI `whisper` (PyTorch dependency, slower); `small.en` (weaker accent and proper-noun accuracy). | ~1.6 GB disk / VRAM on CUDA (`large-v3-turbo`); ~150 MB on CPU fallback (`base.en`). |
| **Text-to-Speech** | `piper-tts` behind `TextToSpeech` protocol + `pywin32` SAPI fallback | High-quality local neural voices with zero cloud calls; SAPI guarantees speech output even if Piper voice models are absent. | Cloud TTS (latency/cost); Edge-TTS (unofficial network dependency). | Maintained `piper-tts` (`OHF-Voice/piper1-gpl`) is **GPL-3.0**—acceptable for personal/portfolio use, behind a clean interface for easy replacement before any commercial distribution. |
| **Browser/Gmail Launch** | Chrome `--profile-directory` + `mail.google.com/mail/u/N/` | Simple, reliable, zero credential handling; Playwright stays focused on UI testing. | Playwright automation (heavy, brittle for logged-in personal profiles). | Relies on user-configured profile directory names. |
| **Frontend Animation** | `motion` (`motion/react`) | Current package name after Framer Motion rebrand. | Legacy `framer-motion` package name. | None; drop-in successor. |
| **Browser Extension Bridge** | Chrome Native Messaging over per-user Named Pipe | Authenticated by Chrome/Edge extension ID in `HKCU` with no open localhost port required; Named Pipe checks live consent/pause state. | Localhost HTTP with one-time pairing token (extra port exposure); direct decoupled SQLite writes (bypasses pause state). | Unpacked extension requires pasting the 32-char Extension ID once (`ADR-0007`). |

---

## 3. Validated Architectural Refinements

These refinements were identified during architecture validation and apply across upcoming phases without altering finalized baseline decisions:

1. **No PyTorch dependency:** Run Silero VAD on `onnxruntime` directly instead of installing `torch`.
2. **Keyword-gated `"Hey Infinity"` wake first:** Use Silero VAD ONNX + `faster-whisper` keyword gating (`wake_word_engine = "stt"`) by default in Phase 1; custom `hey_infinity.onnx` wake-word training for `openWakeWord` is tracked in `FUTURE_SCOPE.md` (`FS-001`).
3. **GPL-3.0 isolation for Piper:** Wrap Piper behind a `TextToSpeech` protocol with a Windows SAPI (`pywin32`) fallback.
4. **No Playwright for Gmail shortcuts:** Launch Chrome with `--profile-directory` and account index URLs; keep Playwright for E2E UI tests.
5. **Motion package rename:** Use `motion` (`motion/react`) in Phase 2 instead of `framer-motion`.
6. **PyInstaller `--onedir` sidecar:** Avoid `--onefile` to prevent AV false positives and slow startup.
7. **Hardened local API (Phase 2):** Bind strictly to `127.0.0.1` on an ephemeral port, authenticate with a per-launch bearer token passed from Tauri, validate the `Host` header (DNS-rebinding protection), and restrict CORS to the Tauri origin.
8. **Backend-to-UI push channel (Phase 2):** Expose WebSocket or SSE events for live voice states, focus timers, and notifications.
9. **Windows notification action buttons (Phase 2 verification):** Tauri's desktop notification plugin has limited action-button support on Windows; verify in Phase 2 and fall back to a small always-on-top Tauri nudge window or native WinRT toast if needed.
10. **Supabase Auth prerequisite (Phase 4):** Per-user RLS requires Supabase Auth; sync is disabled until the user signs in.
11. **Gemini free-tier privacy notice (Phase 5):** Explicitly inform users in the UI that free-tier prompts may be used by Google; never send raw activity histories.
12. **Event-driven monitoring + idle detection (Phase 6):** Use `SetWinEventHook(EVENT_SYSTEM_FOREGROUND)` and `GetLastInputInfo` (duration since last input only, never keystrokes), plus UWP `ApplicationFrameHost.exe` child-process resolution.

---

## 4. Implemented: Phase 0 Foundation

All components below are **Implemented and Tested** in `backend/infinity/`.

### 4.1 Path Resolution (`infinity/config/paths.py`)
- `app_config_dir()` resolves `%APPDATA%\Infinity` (fallback: `~/AppData/Roaming/Infinity`).
- `app_data_dir()` resolves `%LOCALAPPDATA%\Infinity` (fallback: `~/AppData/Local/Infinity`).
- `default_config_file()` returns `app_config_dir() / "config.toml"`.
- `resolve_config_file()` returns `INFINITY_CONFIG_FILE` if set, otherwise `default_config_file()`.
- Environment variables are read at call time (not import time), enabling clean test isolation.

### 4.2 Typed Settings (`infinity/config/settings.py`)
- `Settings(BaseSettings)` uses `env_prefix="INFINITY_"`, `env_file=".env"`, `extra="ignore"`.
- **Source precedence (highest to lowest):**
  1. Explicit keyword arguments (`init_settings`)
  2. Environment variables (`env_settings`)
  3. `.env` file (`dotenv_settings`)
  4. TOML file (`TomlConfigSettingsSource(settings_cls, toml_file=resolve_config_file())`)
  5. Field defaults
- A missing `config.toml` file is silently ignored and falls back to defaults.
- Derived properties (`resolved_data_dir`, `resolved_log_dir`, `resolved_model_dir`) compute default local paths without creating directories at import time.
- `ensure_directories(settings)` creates directories explicitly when called by the CLI/runtime.

### 4.3 Logging (`infinity/utils/logging.py`)
- `configure_logging(settings)` configures the `"infinity"` logger (`propagate=False`) with a `RotatingFileHandler` (`infinity.log`, 5 MB max, 5 backups, UTF-8, `delay=True`) and an optional `StreamHandler` when `log_to_console=True`.
- **Idempotency:** Handlers created by `configure_logging` are tagged with `_infinity_owned = True` and closed/removed before re-attaching on subsequent calls.
- **Privacy invariant:** Voice transcripts and raw user content must never be logged at `INFO` level or above.

### 4.4 CLI Entrypoint (`infinity/__main__.py`)
- `argparse`-based CLI supporting `--version` and `info` (and default help when invoked with no subcommand).
- Catches `pydantic.ValidationError` and prints field-level diagnostics to `stderr` with exit code `2`.

### 4.5 Test Layout (`backend/tests/`)
- `conftest.py` captures `REAL_MODEL_DIR` (`INFINITY_TEST_MODEL_DIR` or `%LOCALAPPDATA%\Infinity\models`) at import time, then provides an `autouse` fixture that isolates `APPDATA`, `LOCALAPPDATA`, `INFINITY_*` environment variables, and working directory (`tmp_path`) per test.
- Pytest markers: `unit`, `integration`, `hardware` (`scripts/check.ps1` runs `-m "not hardware"`; CI runs `-m "not hardware and not integration"`).

---

## 5. Implemented: Phase 1 — Voice Foundation & Listening Accuracy Upgrade (`CHANGE-002`, `CHANGE-003`, `CHANGE-004`)

All components below are **Implemented and Tested** in `backend/infinity/` (version `0.2.0`).

### 5.1 Module Responsibilities
- **Core (`infinity/core/`):**
  - `events.py`: Thread-safe `EventBus` (`voice.state_changed`, `voice.wake_detected`, `command.received`, `command.completed`) isolating subscriber exceptions.
  - `intents.py`: Frozen `Intent` and `CommandResult` dataclasses (`control: "pause" | "shutdown" | None`).
  - `tool_registry.py`: Allowlisted `ToolRegistry` enforcing Pydantic parameter validation, `requires_confirmation` gating, and exception isolation. This is the exact seam where Phase 5 Gemini function calling will plug in.
  - `command_router.py`: Deterministic normalizer (case, smart quotes, punctuation, `"Infinity"` wake prefixes, spoken fillers, politeness/time modifiers), `extract_wake_command()` keyword gate with word-boundary enforcement, and flexible regex matcher for `open_app`, `get_time`, `get_date`, `pause_listening`, `help`, `shutdown`, `empty`, and `unknown`.
  - `assistant.py`: Transport-agnostic `Assistant.handle_text(text)` shared by voice mode, text REPL, and the future Phase 2 FastAPI server.
  - `bootstrap.py`: Composition root (`build_assistant`, `build_voice_manager`) wiring dynamic app-registry `initial_prompt`, pre-wake preroll, PTT, and interactive callbacks while keeping `__main__.py` thin.
- **Automation (`infinity/automation/`):**
  - `default_apps.toml` + `app_registry.py`: Validated `AppEntry` definitions merged with optional `%APPDATA%\Infinity\apps.toml`, duplicate-alias detection, and exact + compact + unambiguous token-subset + `difflib` (`cutoff=0.75`) resolution.
  - `app_controller.py`: Launches `exe` (`subprocess.Popen` with `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`, never `shell=True`), `uri` (`os.startfile`), and `aumid` (`explorer.exe shell:AppsFolder\<AUMID>`). Launch verification waits up to `1.0 s`: `TimeoutExpired` or exit code `0` succeeds; non-zero exit succeeds if `verify="none"` (handling Windows `explorer.exe` returning exit code `1` on success) or if `psutil` finds the process running.
- **Voice (`infinity/voice/`):**
  - `audio.py`: `16000 Hz` / `1280` samples (`80 ms`) constants and pure-numpy `resample_int16`.
  - `cuda_support.py`: Idempotently discovers pip-installed `site-packages/nvidia/*/bin`, calls `os.add_dll_directory`, and prepends to `PATH` so `ctranslate2` can lazily load cuBLAS/cuDNN on Windows.
  - `model_manager.py`: Downloads and verifies openWakeWord, Silero VAD, Whisper (resolving `faster_whisper.utils._MODELS` cache folders), and Piper voice files under `%LOCALAPPDATA%\Infinity\models`.
  - `microphone.py`: `sounddevice.InputStream` producer with bounded drop-oldest frame queue, automatic native-rate capture + 16 kHz resampling fallback, Host API + Windows default device listing, `measure_audio_levels()`, and `MicrophoneError` wrapping.
  - `wake_word.py`: Optional `WakeWordDetector` wrapping `openWakeWord` ONNX (`hey_infinity.onnx`) with threshold (`0.5`) and `2.0 s` refractory window (used when `wake_word_engine = "openwakeword"`).
  - `vad.py`: `SileroVad` wrapping `openwakeword.vad.VAD` (`frame_size=640`, evenly dividing `1280`) + deterministic frame-counted `SpeechEndpointer` (`threshold=0.45`, `160 ms` speech start = 2 frames, `750 ms` silence end = 10 frames, `5.0 s` no-speech timeout, `15.0 s` max utterance, `seed_preroll()` pre-wake handoff, trailing silence trimmed to `160 ms`).
  - `speech_to_text.py`: `SpeechToText` wrapping `faster-whisper` (`large-v3-turbo`/`float16` on CUDA or `base.en`/`int8` on CPU when `"auto"`), with `normalize_audio_for_stt()`, dynamic `initial_prompt`, configurable confidence thresholds (`-1.2` / `0.75`), and warm-up verification with automatic CPU fallback.
  - `text_to_speech.py`: `PiperTTS` (`piper_tts`) wrapped in permanent-failover `FallbackTTS` with Windows `SapiTTS` (`pywin32`).
  - `chime.py`: Non-blocking `880 Hz`, `120 ms` Hanning-windowed wake chime (toggleable via `wake_chime_enabled`).
  - `voice_manager.py`: Worker-thread state machine supporting default Silero VAD + STT `"Hey Infinity"` keyword wake mode (inline execution or chime + follow-up capture), optional `openWakeWord` ONNX mode with rolling pre-wake preroll handoff, Push-to-Talk (`trigger_listen()`), interactive callbacks, self-trigger suppression, and exponential microphone reconnect backoff (`1 s` to `30 s`).

### 5.2 Voice State Machine & Self-Trigger Suppression

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> CAPTURING: wake word detected (+ chime + endpointer.reset)
  CAPTURING --> IDLE: NO_SPEECH_TIMEOUT (5 s)
  CAPTURING --> TRANSCRIBING: SPEECH_ENDED (750 ms silence) / MAX_LENGTH (15 s)
  TRANSCRIBING --> SPEAKING: low confidence ("Sorry, I didn't catch that.")
  TRANSCRIBING --> PROCESSING: confident transcript
  PROCESSING --> SPEAKING: Assistant CommandResult
  SPEAKING --> IDLE: playback done -> mic.clear() + wake.reset()
  SPEAKING --> PAUSED: control == "pause"
  SPEAKING --> STOPPED: control == "shutdown"
  PAUSED --> IDLE: resume() -> mic.clear() + wake.reset()
```

- **Self-trigger suppression:** While in `SPEAKING`, incoming frames are not routed to the wake detector. Immediately after `tts.speak()` finishes (in a `finally` block), `VoiceManager` flushes all buffered frames via `mic.clear()` and resets wake-word state via `wake.reset()`.
- **Privacy logging invariant:** `Assistant.handle_text()` and `VoiceManager.run_once()` log user transcripts strictly at `DEBUG` level, never at `INFO` or above.

### 5.3 Measured Phase 1 Performance (16 GB RAM, 8 GB NVIDIA GPU, `CHANGE-003`)
- Idle detector inference (60 s simulated audio, Silero VAD ONNX): well under **5%** of 1 CPU core.
- STT active device: **`cuda` (`large-v3-turbo`, `float16`)**, median transcription latency **~445 ms** (5 runs on a ~2.9 s utterance).
- Process RSS with Silero VAD + Piper + CUDA `large-v3-turbo` loaded: **~1 GB** (`INFINITY_VOICE__STT_DEVICE=cpu` available for lower-RAM CPU-only `base.en` operation).

---

## 6. Implemented: Phase 2 — Desktop Application (`CHANGE-005`, `ADR-0003`)

All components below are **Implemented and Tested** across `backend/infinity/api/`, `backend/infinity/config/writer.py`, `desktop/src-tauri/`, and `desktop/src/` (version `0.3.0`).

### 6.1 Local Authenticated API & Sidecar Bridge (`backend/infinity/api/`)
- **`security.py`:**
  - `HostHeaderMiddleware` (pure ASGI middleware covering both HTTP and WebSocket scopes) strictly allows `127.0.0.1[:port]` and `localhost[:port]` to mitigate DNS-rebinding attacks.
  - Constant-time Bearer token authentication (`hmac.compare_digest`) required on every `/api/v1/*` route.
  - Strict CORS restricted to Tauri origins (`http://tauri.localhost`, `https://tauri.localhost`, `tauri://localhost`), adding `http://localhost:1420` / `http://127.0.0.1:1420` exclusively in `development`.
- **`events_ws.py` (`EventHub`):** Bridges synchronous `EventBus` callbacks onto the asyncio event loop (`call_soon_threadsafe`) and pushes JSON events over `/api/v1/events`. Enforces first-message JSON token authentication (`{"type": "auth", "token": "..."}` within 5 s) so bearer tokens never appear in WebSocket URLs or logs.
- **`runtime.py` (`BackendRuntime`):** Coordinates `Settings`, `Assistant`, `AppRegistry`, bounded session activity history, microphone device listing, interactive `mic-test` (guarded with HTTP 409 while voice is actively capturing), atomic `config.toml` updates (`writer.py`), and background-threaded `VoiceManager` loading. Starts in **`standby`** by default (`desktop.auto_start_voice = false`) so desktop launch remains lightweight.
- **`app.py` (`create_app`, `run_server`) & `infinity serve`:** Binds strictly to `127.0.0.1:0` (OS-assigned ephemeral port), reads the per-launch bearer token from `stdin` (`--token-stdin`), emits `INFINITY_READY {"host": "127.0.0.1", "port": <port>}` once accepting connections, and supports clean shutdown via `POST /api/v1/shutdown`.

### 6.2 Thin Tauri 2 Rust Shell (`desktop/src-tauri/src/`)
- **`sidecar.rs`:** Generates a 32-byte cryptographically random hex token (`OsRng`), resolves the sidecar binary (explicit `INFINITY_DEV_PYTHON`, packaged `resources/backend/infinity-backend.exe`, or dev `backend/.venv/Scripts/python.exe`), spawns it with `CREATE_NO_WINDOW`, assigns it to a Win32 Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) to prevent orphaned processes on crashes, writes the token over stdin, parses `INFINITY_READY`, verifies `/api/v1/health`, and shuts it down gracefully on exit.
- **`tray.rs`:** Windows system tray icon and menu (`Show / Hide Infinity`, `Pause / Resume Voice`, `Push-to-Talk`, `Quit Infinity`) plus optional minimize-to-tray on window close.
- **`nudge.rs`:** Manages the hidden, borderless, always-on-top `nudge` WebView window positioned bottom-right above the taskbar, resolving `ARCHITECTURE.md` refinement #9 for reliable Windows interactive action buttons.
- **`lib.rs`:** Wires `tauri-plugin-single-instance`, `tauri-plugin-autostart`, and `tauri-plugin-notification` alongside minimal IPC commands (`get_backend_connection`, `set_minimize_to_tray`, `show_nudge`, `dismiss_nudge`, `emit_nudge_action`, `send_os_notification`, `get_autostart_enabled`, `set_autostart_enabled`).

### 6.3 React + TypeScript Frontend (`desktop/src/`)
- **Strict Separation:** React renders state and dispatches typed requests through `InfinityApiClient` (`src/lib/api.ts`), `InfinityEventSocket` (`src/lib/ws.ts`), and `useAppStore` (`src/stores/appStore.ts`); zero business rules live in the UI.
- **Solid-Color Design System:** Offline-bundled IBM Plex Sans font, charcoal dark default + light theme tokens in `src/index.css`, subtle 1 px borders, solid slate-cobalt accent (`#4A78B8`), and `motion` animations gated by `useReducedMotion()`.
- **PyInstaller `--onedir` Sidecar:** `backend/infinity_sidecar.spec` + `scripts/build_sidecar.ps1` bundle `infinity-backend.exe` + `_internal/` (`367.9 MB`) into `desktop/src-tauri/resources/backend/`, verified with a standalone smoke test.

---

## 7. Implemented: Phase 3 — Extended Desktop Automation & Workflows (`CHANGE-006`, `ADR-0004`)

All components below are **Implemented and Tested** across `backend/infinity/automation/`, `backend/infinity/core/`, `backend/infinity/api/`, and `desktop/src/pages/AutomationPage.tsx` (version `0.4.0`).

### 7.1 Automation Persistence & Controllers (`backend/infinity/automation/`)
- **`app_store.py` (`AppStore`):** Thread-safe atomic TOML CRUD over user `%APPDATA%\Infinity\apps.toml` merged cleanly on top of packaged `default_apps.toml`, validating duplicate aliases across all entries before writing via temp file + `os.replace()`. Implements `AppResolver` protocol so `OpenApplicationTool` reflects edits immediately without sidecar restart.
- **`app_discovery.py` (`FS-004`):** On-demand Windows Start Menu `.lnk` resolver (`pywin32` `WScript.Shell`) + Store AUMID discovery (`Get-StartApps`), filtering uninstallers/docs and annotating `already_registered`.
- **`browser_controller.py` (`BrowserController`):** Read-only parser for Chrome/Edge `Local State` (`profile.info_cache`), live dynamic profile resolution (`resolve_browser_profile`, `profile_implies_email` — matching friendly display names/emails at runtime with zero hardcoding), strict `http`/`https` URL validator (rejecting `javascript:`, `file://`, and non-web schemes before normalization), and non-shell `subprocess.Popen` launcher supporting `--profile-directory=...` and Gmail `mail.google.com/mail/u/<N>/`.
- **`file_controller.py` (`FileController`):** Safe non-destructive Windows folder/file opening (`os.startfile`), listing, built-in user-folder aliases (`Desktop`, `Documents`, `Downloads`, etc.), bookmark resolution, and protected-system-root guards (`C:\Windows`, `C:\Program Files`, `C:\ProgramData`) on folder creation.
- **`automation_store.py` (`AutomationStore`):** Atomic TOML CRUD for `%APPDATA%\Infinity\automation.toml` storing `GmailShortcut`, `WebsiteBookmark`, and `FolderBookmark` definitions with singular/plural, exact, and fuzzy resolution.
- **`target_resolver.py` (`TargetResolver`):** Unified offline resolver for natural `"open <target>"` commands across apps, folders, website bookmarks, Gmail shortcuts, live Chrome/Edge profiles, and workflows, supporting singular/plural variants, explicit type hints (`folder`, `app`, `email`/`gmail`/`mail`/`inbox`, `profile`/`chrome`/`edge`, `website`), and ambiguity reporting when two different entity types share an exact name.
- **`workflow_engine.py` (`WorkflowStore`, `WorkflowEngine`):** Atomic TOML CRUD for `%APPDATA%\Infinity\workflows.toml` (including `create_placement_template()`). Executes discriminated-union steps (`open_app`, `open_browser_profile`, `open_gmail`, `open_folder`, `open_file`, `wait`) strictly through `ToolRegistry.invoke()`, verifies every step, honors `stop_on_error`, and publishes `workflow.started`, `workflow.step_completed`, and `workflow.completed` over `EventBus` -> WebSocket `/api/v1/events`.

### 7.2 Tool Registry, Router & UI Integration
- Added allowlisted tools: `open_browser_profile`, `open_url`, `open_gmail_account` (resolving saved shortcuts and falling back dynamically to live Chrome/Edge profiles by friendly name), `open_folder`, `open_file`, `create_folder`, and `run_workflow` (`backend/infinity/core/tools/`).
- Extended `CommandRouter` & `Assistant` with `TargetResolver` for unified offline resolution while preserving 100% Phase 1 command compatibility, and enriched Whisper's `initial_prompt` with saved apps, workflows, shortcuts, website bookmarks, and live Chrome/Edge profile names.
- Promoted **Automation** to active desktop navigation (`AutomationPage.tsx`) with 3 tabs (**Workflows** with live per-step WebSocket verification & custom builder using friendly profile dropdowns, **App Registry** with CRUD + `FS-004` scanner, and **Profiles, Gmail, Websites & Folders** with one-click Open Chrome/Edge & Open Gmail on live detected profiles).

---

## 8. Implemented: Phase 4 — Task Management & Local-First Sync (`CHANGE-008`, `ADR-0005`)

All components below are **Implemented and Tested** across `backend/infinity/database/`, `backend/infinity/productivity/`, `backend/infinity/sync/`, `backend/alembic/`, `supabase/migrations/`, `backend/infinity/api/`, and `desktop/src/pages/TasksPage.tsx` (version `0.5.0`).

### 8.1 SQLite Persistence & Migrations (`backend/infinity/database/`, `backend/alembic/`)
- **`models.py`, `0001_initial_tasks_and_sync.py` & `0002_daily_tasks.py`:** Defines `tasks` (UUID primary key, `status`, `priority`, `category`, `recurrence`, `recurrence_date` local `YYYY-MM-DD`, `due_at`, `estimated_minutes`, `completed_at`, `deleted_at` soft-delete tombstone, monotonic `sync_version`), `sync_outbox` (coalesced mutation queue with retry attempts, `last_error`, `next_retry_at`), and `sync_state` (`user_id`, `user_email`, `last_pulled_at`, `last_sync_at`).
- **`engine.py` (`DatabaseManager`) & `migrations.py` (`run_migrations`):** Opens `%LOCALAPPDATA%\Infinity\infinity.db` with `WAL` journaling, `foreign_keys=ON`, and `busy_timeout=5000`; executes Alembic `upgrade head` programmatically on startup from either source tree or PyInstaller `sys._MEIPASS`.
- **`task_repository.py` (`TaskRepository`):** Encapsulates CRUD queries, idempotent `rollover_daily_tasks()` (resetting `daily` tasks whose `recurrence_date < local_today` back to `todo` while shifting any `due_at` time-of-day to today), pending outbox enqueueing/coalescing within the same DB transaction, first-login unsynced backfill, last-write-wins remote row convergence (preserving soft-delete tombstones), and `purge_all()`.
- **`data_transfer.py`:** Builds `LocalDataExport` JSON bundles (scrubbing any credential keys from TOML configs) and exposes confirmed `purge_local_tasks()`.

### 8.2 Domain Service, Tool Registry & Offline Sync (`backend/infinity/productivity/`, `backend/infinity/sync/`)
- **`task_service.py` (`TaskService`) & `runtime.py`:** Validates task inputs, tracks last local rollover date in memory to trigger idempotent daily task resets on startup, read calls, remote sync pulls, and a 60-second background rollover check (`infinity-daily-rollover`), calculates `TaskSummary` metrics (pending, completed, overdue, completion %, breakdown by priority), and publishes `tasks.updated` over `EventBus`.
- **`credentials.py`, `supabase_client.py`, `sync_service.py`:** Lightweight `httpx` GoTrue Auth + PostgREST client (`SupabaseClient`), Windows Credential Manager token storage (`KeyringSecretStore`) plus `MemorySecretStore` for tests, optional background auto-sync scheduler with exponential retry backoff (`30s`–`900s`), and Supabase Postgres RLS schemas (`supabase/migrations/001_initial_rls.sql`, `002_daily_tasks.sql`).
- **`task_tools.py` & Router:** Allowlisted `create_task`, `list_tasks`, `complete_task`, and `delete_task` tools callable via voice/text commands and Phase 5 Gemini tool-calling, plus REST/WebSocket routes (`/api/v1/tasks*`, `/api/v1/sync/*`, `/api/v1/data/*`) and the desktop **Tasks** screen, Home Tasks Overview card, and **Sync & Data** settings tab.

---

## 9. Implemented: Phase 5 — Gemini AI & Agentic Intelligence (`CHANGE-009`, `ADR-0006`)

All components below are **Implemented and Tested** across `backend/infinity/ai/`, `backend/infinity/core/`, `backend/infinity/api/`, and `desktop/src/` (version `0.6.0`).

### 9.1 AI Core, Context, Credentials & Permissions (`backend/infinity/ai/`)
- **`credentials.py` (`GeminiKeyStore`):** Stores a labeled pool of Gemini API keys exclusively in Windows Credential Manager via `KeyringSecretStore(service_name="Infinity.Gemini")` (transparently migrating legacy single-key entries and supporting `INFINITY_GEMINI_API_KEY` / `GEMINI_API_KEY` env overrides), exposing only masked previews (`AIKeyView`) and per-key cooldown state while keeping raw keys out of `config.toml`, SQLite, logs, and `LocalDataExport`.
- **`context_builder.py` (`ContextBuilder`):** Builds compact `system_instruction` text containing local date/time, registered app names, saved workflows, bookmarks, Gmail shortcuts, detected browser profiles, and up to 20 active task summaries—never raw activity histories or secrets.
- **`gemini_client.py` (`GoogleGenAIClient`):** Thin `GeminiProvider` adapter over `google-genai` (`gemini-3.6-flash` default, plus `list_models()` filtered strictly to `generateContent`-capable text/tool Gemini models), dynamically converting `ToolRegistry.tools()` Pydantic schemas into `types.FunctionDeclaration` definitions and normalizing SDK/transport errors into `AIProviderError` with retryability classification (`429`/`401`/`403` vs non-failover errors).
- **`permissions.py` (`PermissionManager`):** Validates tool membership and Pydantic arguments before approval, enforces `"destructive"` (pauses on `delete_task`, `create_folder`, and `requires_confirmation=True`) vs. `"all"` confirmation policies, and manages a TTL-bounded (`180 s`) thread-safe `PendingConfirmation` queue.
- **`orchestrator.py` (`AgentOrchestrator`):** Executes a bounded multi-turn Planner → PermissionManager → Executor → Verifier loop over `ToolRegistry` with sticky active-key pinning and automatic `429`/auth failover (zero retry overhead on subsequent requests and no retry amplification on timeouts), emits `ai.confirmation_required`, `ai.confirmation_resolved`, and `ai.plan_completed` events, supports resumption after approval (`resolve_confirmation`), and handles voice/text `"confirm"` / `"cancel"` phrases.

### 9.2 Hybrid Routing, Local API & Desktop UI
- **`Assistant.handle_text()` (`assistant.py`):** Resolves any active single pending confirmation first, runs deterministic `CommandRouter` offline, and falls back to `AgentOrchestrator` only on `unknown` intents or unresolved compound/natural-language `open_*` queries when AI is enabled and configured.
- **API & UI:** Exposes `/api/v1/ai/{status,key,keys/{id}/activate,keys/{id},test,models,confirmations,confirmations/{id}/approve,confirmations/{id}/reject}` plus WebSocket snapshot `ai_status`, the **Settings → AI Assistant** tab (privacy/free-tier acknowledgment, live compatible model discovery + custom model ID input, policy selectors, Credential Manager multi-key pool controls), and `PendingConfirmationsBanner` on Home and Voice screens.

---

## 10. Implemented: Phase 6 — Activity Monitoring (`CHANGE-013`, `ADR-0007`)

All components below are **Implemented and Tested** across `backend/infinity/monitoring/`, `backend/alembic/versions/0003_activity_monitoring.py`, `backend/infinity/core/tools/monitoring_tools.py`, `browser-extension/`, `desktop/src/pages/ActivityPage.tsx`, and `desktop/src-tauri/src/tray.rs` (version `0.7.0`).

### 10.1 Local Schema, Classifier & Service (`backend/infinity/monitoring/`, `backend/alembic/`)
- **`0003_activity_monitoring.py` & `models.py`:** Adds local-only `activity_sessions` (`kind`, `subject`, `identifier`, `category`, `browser`, optional `window_title`, `notes`, `started_at`, `ended_at`, `duration_seconds`) and `activity_rules` (unique `(kind, pattern)` user overrides). Activity logs never sync to Supabase.
- **`classifier.py` (`ActivityClassifier`):** Resolves app executables and normalized domains (`normalize_domain()` rejecting non-HTTP/HTTPS schemes) in strict precedence: user `activity_rules` → `AppStore` entries → built-in defaults → `unknown`.
- **`activity_service.py` (`ActivityService`):** Enforces explicit `consent_granted` gating, supports indefinite or timed pause (`paused_until`), discards sub-`min_session_s` alt-tab flickers, closes active sessions at `now - idle_seconds` when idle begins, deduplicates overlapping `website` sessions against browser `app` sessions in `daily_summary()`, and logs manual offline activities.

### 10.2 Win32 Monitoring & Chrome/Edge Native Messaging
- **`windows_monitor.py` (`WindowsMonitor`):** Hooks `EVENT_SYSTEM_FOREGROUND` via `SetWinEventHook` on a dedicated Win32 message-pump thread (`ctypes`), resolves UWP `ApplicationFrameHost.exe` child PIDs via `EnumChildWindows` without admin privileges, and queries `GetLastInputInfo` + wraparound-safe `GetTickCount()` every 5 s (plus sleep-gap closure).
- **`pipe_server.py`, `native_host.py`, `native_installer.py`, & `browser-extension/`:** Least-privilege MV3 extension (`tabs`, `idle`, `nativeMessaging`, `storage`, `alarms`; `incognito: not_allowed`) strips URLs to hostnames and communicates via 4-byte length-prefixed JSON (`infinity native-host`) over a current-user SID DACL Named Pipe (`\\.\pipe\infinity.monitoring.<sid_hash>`), registered in `HKCU` for Chrome and Edge.
- **Tools, UI & Tray:** Registers `log_manual_activity`, `get_activity_summary`, `pause_monitoring`, and `resume_monitoring`, exposes `/api/v1/monitoring/*` routes, adds **Activity** (`ActivityPage.tsx`) + Home **Activity Today** card + Settings monitoring controls, and adds **Pause / Resume Monitoring** to the Windows system tray.
