# ADR-0001: Baseline Technology Stack and Phase 0 Validated Refinements

- **Status:** Accepted
- **Date:** 2026-12-06
- **Related Change:** `CHANGE-001`

## Context

Infinity is a local-first Windows desktop assistant combining continuous low-overhead voice activation, desktop automation, task management, balanced focus monitoring, wellness reminders, and optional cloud AI/sync. The project requires a maintainable architecture that runs comfortably on a personal Windows laptop without requiring an NVIDIA GPU or paid subscriptions during development.

## Decision

Adopt the finalized baseline stack with targeted engineering refinements that preserve all baseline decisions while avoiding bloat, licensing traps, and security weaknesses:

1. **Python 3.11** as the primary backend language (`pydantic` + `pydantic-settings` for typed config; `ruff`, `pyright`, `pytest` for quality).
2. **Tauri 2 + Rust + React + TypeScript** (with Tailwind CSS, shadcn/ui, `motion`, Zustand, Recharts, Lucide React) for the Windows desktop shell, keeping Rust thin and all business logic in Python.
3. **PyInstaller `--onedir` sidecar** to package the Python FastAPI backend for Tauri, communicating over `127.0.0.1` on an ephemeral port with a per-launch bearer token, `Host` header validation, strict Tauri-origin CORS, and a WebSocket/SSE event channel.
4. **Local CPU-capable voice stack:** `sounddevice`, **Silero VAD via ONNX (`onnxruntime`)** instead of PyTorch, `faster-whisper` (CUDA `large-v3-turbo` / CPU `base.en` `int8`) for keyword-gated `"Hey Infinity"` wake detection and speech-to-text, optional `openWakeWord` ONNX for a future custom `hey_infinity.onnx` model, and `piper-tts` behind a `TextToSpeech` protocol with a Windows SAPI (`pywin32`) fallback.
5. **Direct Chrome profile launching** (`--profile-directory` + `mail.google.com/mail/u/N/`) for Gmail/browser shortcuts, keeping Playwright focused on UI testing.
6. **SQLite + SQLAlchemy 2 + Alembic** for primary local storage, with **optional Supabase PostgreSQL + Auth + RLS** synchronized via an outbox queue.
7. **Google Gemini API (`google-genai`)** routed strictly through an allowlisted `ToolRegistry` and `PermissionManager`, with secrets stored in Windows Credential Manager (`keyring`).
8. **Canonical documentation at repository root** (`PROJECT_EXPLANATION.md`, `ARCHITECTURE.md`, `CHANGELOG.md`) with supporting docs and ADRs under `docs/`.

## Alternatives Considered

- **Electron instead of Tauri 2:** Rejected due to higher idle RAM consumption (~150+ MB vs. WebView2 shell).
- **Official `silero-vad` pip package (PyTorch):** Rejected because it pulls ~1 GB of PyTorch dependencies when `onnxruntime` is already present for `openWakeWord` and `faster-whisper`.
- **PyInstaller `--onefile`:** Rejected due to slow extraction startup and frequent Windows Defender false positives.
- **LangChain / LangGraph for Phase 5:** Rejected to avoid unnecessary abstraction overhead; a custom Python `ToolRegistry` + router is simpler, safer, and easier to test.
- **Unauthenticated localhost HTTP for the Chrome extension:** Rejected in favor of Chrome Native Messaging (or authenticated pairing) to avoid exposing local endpoints to arbitrary web pages.

## Consequences

- **Positive:** Lightweight local footprint, no PyTorch bloat, strong local security boundary, clear separation of concerns, and easy replacement of GPL-3.0 `piper-tts` if commercial distribution is ever considered.
- **Negative / Trade-offs:** Requires Rust and Visual Studio C++ Build Tools before Phase 2; PyInstaller `--onedir` sidecar will be ~300–600 MB; training a dedicated custom `hey_infinity.onnx` wake model for `openWakeWord` is tracked as an optional future optimization (`FS-001`).
