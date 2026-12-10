# Infinity

Infinity is a local-first Windows desktop personal assistant combining voice control, desktop automation, task management, balanced focus monitoring, and wellness reminders, powered by a Python backend, Tauri 2 + React desktop interface, SQLite local persistence, and optional Gemini AI and Supabase cloud synchronization.

## Current Status

**Phase 6 — Activity Monitoring** (implemented and verified on `feature/phase6-activity-monitoring`, `CHANGE-001`–`CHANGE-014`).

Implemented: backend configuration & atomic TOML persistence (`config.toml`, `apps.toml`, `automation.toml`, `workflows.toml`), rotating logging, local voice pipeline (`"Hey Infinity"` / `"Infinity"` Silero VAD + `faster-whisper` keyword-gated wake mode with optional custom `openWakeWord` ONNX support and `--ptt` Push-to-Talk, NVIDIA CUDA `large-v3-turbo` auto-detection + CPU `base.en` fallback, Piper TTS with Windows SAPI fallback), deterministic offline command router (apps, Gmail shortcuts, folders, workflows, tasks, activity monitoring, time/date), optional Google Gemini tool-calling agent (`google-genai` SDK, minimal grounded context, `PermissionManager` confirmation gates, multi-key `keyring` pool with sticky failover, and local-first hybrid routing), allowlisted `ToolRegistry`, TOML application registry with CRUD UI & on-demand Windows Start Menu/Store app discovery (`FS-004`), Chrome/Edge `--profile-directory` & Gmail `mail/u/N` shortcuts, safe file/folder ops & bookmarks, declarative multi-step verified workflows (with starter Placement Workspace template and live WebSocket step verification), local-first SQLite + SQLAlchemy 2 + Alembic task management (`infinity.db`, CRUD, priorities/categories/deadlines, daily recurring tasks, soft-delete tombstones, completion % analytics, JSON export & confirmed purge), optional Supabase Auth + RLS transactional outbox sync (`keyring` token storage), consent-first local activity monitoring (`SetWinEventHook` foreground tracking, `GetLastInputInfo` idle detection, UWP child-process resolution, Chrome/Edge MV3 Native Messaging extension over per-user Named Pipe, manual offline activity logging, 1-click category rules, and UI/system tray pause controls), authenticated local FastAPI + WebSocket server, Tauri 2 + React + TypeScript desktop app (Standby-first launch, system tray, single-instance, autostart, Home/Voice/Automation/Tasks/Activity/Settings UI, interactive microphone calibration, and Windows interactive nudge window), PyInstaller `--onedir` sidecar build, and automated backend/frontend/Rust/E2E tests. Focus manager and wellness modules are planned for Phases 7–10.

## Prerequisites

- **Windows 10 / 11** (64-bit)
- **Python 3.11** (required for the backend virtual environment)
- **Node.js 22+ & npm** (for the React + TypeScript desktop UI)
- **Rust (rustup, stable MSVC) + Visual Studio Build Tools (C++) + WebView2** (for the Tauri 2 desktop shell; supports custom install roots such as `D:\DevTools\Rust` and `D:\DevTools\VSBuildTools`)
- **Git**
- **Optional NVIDIA GPU acceleration:** Install with `.\scripts\setup.ps1 -Gpu` to include pip-bundled `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` wheels (no system CUDA Toolkit required; automatically falls back to CPU if unavailable)

## Quick Start

1. Set up the Python virtual environment, install dependencies, and download local voice models:

   ```powershell
   .\scripts\setup.ps1 -Gpu   # omit -Gpu for CPU-only laptops; add -SkipModels to skip downloads
   ```

2. Install desktop UI dependencies:

   ```powershell
   cd desktop; npm install; cd ..
   ```

3. Launch the Tauri 2 desktop app in development mode (spawns the local FastAPI sidecar automatically):

   ```powershell
   .\scripts\dev_desktop.ps1
   ```

4. Or run CLI commands directly:

   ```powershell
   .\scripts\run_dev.ps1 info
   .\scripts\run_dev.ps1 models status
   .\scripts\run_dev.ps1 text
   .\scripts\run_dev.ps1 voice
   ```

5. Build the PyInstaller `--onedir` production sidecar bundle:

   ```powershell
   .\scripts\build_sidecar.ps1
   ```

6. Run all quality checks (Ruff, Pyright, Pytest, TypeScript, Vitest, Vite build, Cargo test, Clippy):

   ```powershell
   .\scripts\check.ps1
   ```

## Documentation

- [PROJECT_EXPLANATION.md](PROJECT_EXPLANATION.md) — Complete project overview, features, workflows, and current status.
- [ARCHITECTURE.md](ARCHITECTURE.md) — Technical architecture, technology decisions, trade-offs, and implemented module designs.
- [CHANGELOG.md](CHANGELOG.md) — Chronological development history with change IDs.
- [docs/implementation-roadmap.md](docs/implementation-roadmap.md) — Phased development roadmap (Phases 0–10).
- [docs/development-standards.md](docs/development-standards.md) — Coding standards, git workflow, and testing conventions.
- [docs/security.md](docs/security.md) — Security and privacy architecture.
