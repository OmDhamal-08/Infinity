# ADR-0003: Desktop Shell, Authenticated Local API Bridge, and Sidecar Lifecycle

- **Status:** Accepted
- **Date:** 2026-12-07
- **Related Change:** `CHANGE-005`

## Context

Phase 2 introduces the Windows desktop application built with Tauri 2 (Rust) and React + TypeScript. The desktop UI must communicate with the local Python backend (`infinity`) for real-time voice state updates, command execution, microphone diagnostics, and settings persistence—without exposing unauthenticated local endpoints to browser tabs or leaving orphan Python/CUDA processes behind if the desktop shell exits unexpectedly.

## Decision

1. **Loopback Ephemeral Port + Stdin Bearer Token Handshake:**
   - The Tauri Rust shell generates a 32-byte cryptographically random hex token (`OsRng`) per launch.
   - Rust spawns the Python sidecar (`infinity serve --host 127.0.0.1 --port 0 --token-stdin --no-console-log`) and writes the token over `stdin` (keeping it out of command-line arguments and process listings).
   - Python binds a socket strictly to `127.0.0.1:0` (OS-assigned ephemeral port, eliminating port-probe TOCTOU races), starts Uvicorn, and prints a single structured line `INFINITY_READY {"host": "127.0.0.1", "port": <port>}` to `stdout`.
   - Rust verifies `GET /api/v1/health` with `Authorization: Bearer <token>`, then exposes `{ base_url, ws_url, token, port }` to React exclusively via Tauri IPC (`get_backend_connection`).
2. **Defense-in-Depth Local API Security:**
   - Constant-time Bearer token validation (`hmac.compare_digest`) on every `/api/v1/*` HTTP route.
   - Pure ASGI `HostHeaderMiddleware` allowing only `127.0.0.1[:port]` and `localhost[:port]` across both HTTP and WebSocket scopes to mitigate DNS-rebinding attacks.
   - Strict CORS restricted to Tauri origins (`http://tauri.localhost`, `https://tauri.localhost`, `tauri://localhost`, plus `http://localhost:1420` / `http://127.0.0.1:1420` only in `development` environment).
   - WebSocket `/api/v1/events` authenticates via a first-message JSON auth frame (`{"type": "auth", "token": "..."}` with 5 s timeout), keeping tokens out of query strings and logs.
3. **Standby-First Launch & Windows Job Object Process Management:**
   - Desktop voice starts in `standby` by default (`desktop.auto_start_voice = false`) so app startup stays under ~1 s without immediately loading heavy Whisper/CUDA models unless opted in.
   - On Windows, Rust assigns the spawned sidecar child process to a Win32 Job Object configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, paired with a graceful `POST /api/v1/shutdown` request on normal app exit. Even on crash or Task Manager termination, Windows automatically reaps the sidecar.
4. **PyInstaller `--onedir` Sidecar Bundled via Tauri Resources:**
   - Production builds package `infinity-backend.exe` + `_internal/` via PyInstaller `--onedir` (`backend/infinity_sidecar.spec`, `scripts/build_sidecar.ps1`) into Tauri `resources/backend/`, avoiding `--onefile` antivirus false positives and temp-directory extraction overhead.
   - Development runs spawn `backend/.venv/Scripts/python.exe -m infinity serve` directly (`scripts/dev_desktop.ps1`) for instant iteration.
5. **Windows Interactive Notification Strategy:**
   - Standard OS notifications use `tauri-plugin-notification`.
   - Because Tauri's desktop notification plugin has limited action-button support on Windows (`ARCHITECTURE.md` refinement #9), interactive action-button nudges (e.g., Phase 7 Focus check-ins) use a hidden, borderless, always-on-top Tauri `nudge` WebView window positioned bottom-right above the taskbar, emitting clicked actions back to the main window via Tauri events.

## Alternatives Considered

- **Fixed localhost port (e.g., `127.0.0.1:8765`):** Rejected due to multi-user/port collision risks.
- **Token in WebSocket query parameter (`?token=...`):** Rejected because query strings are prone to accidental logging and telemetry leaks.
- **PyInstaller `--onefile` with Tauri `externalBin`:** Rejected per `ADR-0001` due to slow startup extraction and frequent Windows Defender false positives.
- **PowerShell / WinRT COM toast scripts for Windows action buttons:** Rejected as brittle across Windows builds and harder to theme consistently than a lightweight Tauri nudge window.

## Consequences

- **Positive:** Fast desktop boot (< 1 s standby), zero orphan sidecar processes on Windows, strong loopback security boundary, reliable interactive action buttons on Windows, and clean separation between thin Rust shell, React UI, and Python business logic.
- **Negative / Trade-offs:** First-time Rust compilation requires Visual Studio C++ Build Tools + Win11 SDK; production `--onedir` sidecar directory adds ~300–600 MB due to ONNX/CTranslate2 binaries.
