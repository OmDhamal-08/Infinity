# Infinity

Infinity is a local-first Windows desktop personal assistant combining voice control, desktop automation, task management, balanced focus monitoring, and wellness reminders, powered by a Python backend, Tauri 2 + React desktop interface, SQLite local persistence, and optional Gemini AI and Supabase cloud synchronization.

## Current Status

**Phase 1 — Voice Foundation & Listening Accuracy** (implemented and verified on `main`, `CHANGE-001`–`CHANGE-003`).

Implemented: backend configuration, rotating logging, local voice pipeline (`"Hey Infinity"` / `"Infinity"` Silero VAD + `faster-whisper` keyword-gated wake mode with optional custom `openWakeWord` ONNX support and `--ptt` Push-to-Talk, NVIDIA CUDA `large-v3-turbo` auto-detection + CPU `base.en` fallback, Piper TTS with Windows SAPI fallback), deterministic offline command router, allowlisted `ToolRegistry`, TOML application registry (`default_apps.toml` + user `apps.toml`), verified Win32 app launcher, CLI (`info`, `devices`, `models`, `text`, `voice`, `mic-test`), unit & integration tests, and voice benchmark script. Desktop UI, advanced automation workflows, task management, Gemini AI, activity monitoring, focus manager, and wellness modules are planned for Phases 2–10.

## Prerequisites

- **Windows 10 / 11** (64-bit)
- **Python 3.11** (required for the backend virtual environment)
- **Git**
- **Optional NVIDIA GPU acceleration:** Install with `.\scripts\setup.ps1 -Gpu` to include pip-bundled `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` wheels (no system CUDA Toolkit required; automatically falls back to CPU if unavailable)
- **Rust (rustup, stable MSVC) + Visual Studio Build Tools (C++) + WebView2** — required starting in Phase 2 for the Tauri desktop application

## Quick Start

1. Set up the Python virtual environment, install dependencies, and download local voice models:

   ```powershell
   .\scripts\setup.ps1 -Gpu   # omit -Gpu for CPU-only laptops; add -SkipModels to skip downloads
   ```

2. Run CLI checks, text REPL, or live voice mode:

   ```powershell
   .\scripts\run_dev.ps1 info
   .\scripts\run_dev.ps1 models status
   .\scripts\run_dev.ps1 text
   .\scripts\run_dev.ps1 voice
   ```

3. Run all quality checks (Ruff lint/format, Pyright type checking, Pytest with coverage):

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
