# ADR-0007: Event-Driven Activity Monitoring and Chrome Native Messaging Bridge

- **Status:** Accepted
- **Date:** 2026-12-10
- **Related Change:** `CHANGE-013`

## Context

Phase 6 introduces local-first activity monitoring across Windows desktop applications, active Chrome/Edge website domains, and manually logged offline activities while enforcing explicit onboarding consent, accessible pause controls, zero keystroke/screenshot capture, and local-only SQLite persistence (`docs/security.md`).

## Decision

1. **Event-Driven Win32 Foreground + Idle Monitoring (`ctypes` + `psutil`) Instead of `pywinauto`:**
   - Capture foreground transitions using `SetWinEventHook(EVENT_SYSTEM_FOREGROUND)` with `WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS` on a dedicated Win32 message-pump thread (`GetMessageW` / `PostThreadMessageW`), avoiding polling of active windows.
   - Resolve Universal Windows Platform (UWP) apps hosted under `ApplicationFrameHost.exe` by enumerating child windows (`EnumChildWindows`) and finding the child window whose `GetWindowThreadProcessId` differs from the host PID, without requiring administrator privileges.
   - Detect user inactivity via `GetLastInputInfo` and 32-bit wraparound-safe `GetTickCount()` arithmetic (elapsed time since last input only—never keystroke or mouse content) and close active sessions at `now - idle_seconds` when idle begins.
2. **Chrome MV3 Extension over Per-User Windows Named Pipe (`native_host.py` + `pipe_server.py`):**
   - Limit extension permissions to `["tabs", "idle", "nativeMessaging", "storage", "alarms"]` with `"incognito": "not_allowed"`, stripping URLs strictly to `hostname` inside the browser before transmission.
   - Register the Native Messaging manifest (`com.infinity.activity`) in `HKCU\Software\Google\Chrome\NativeMessagingHosts` and `HKCU\Software\Microsoft\Edge\NativeMessagingHosts` with zero admin privileges.
   - Bridge `native_host.py` (4-byte length-prefixed JSON stdio) to the running `BackendRuntime` over a per-user Named Pipe (`\\.\pipe\infinity.monitoring.<sid_hash>`) protected by a current-user SID DACL, so browser tracking respects consent/pause state and feeds real-time WebSocket updates without opening an unauthenticated localhost port.
3. **Browser vs. Website Deduplication in Daily Summaries:**
   - Persist `app`, `website`, and `manual` sessions independently in local SQLite (`activity_sessions`, Alembic `0003_activity_monitoring`) and never sync raw activity logs to Supabase.
   - Subtract overlapping `website` domain intervals from browser `app` intervals (`chrome.exe`, `msedge.exe`, etc.) in `ActivityService.daily_summary()` so browsing a site does not double-count screen time.

## Alternatives Considered

- **Adding `pywinauto` for foreground tracking:** Rejected because passive foreground/idle tracking does not need COM UI Automation trees, and skipping `pywinauto` avoids extra PyInstaller bundle size and COM apartment pitfalls.
- **Polling `GetForegroundWindow()` every second:** Rejected in favor of event-driven `SetWinEventHook` for lower idle overhead and immediate transition timestamps.
- **Direct SQLite writes from the Chrome Native Messaging host:** Rejected because a decoupled writer would bypass Infinity's live pause state and fail to emit real-time `EventBus` / WebSocket events needed by the Activity UI and Phase 7 Focus Manager.

## Consequences

- **Positive:** Negligible idle CPU overhead, accurate UWP attribution without admin rights, strict domain-only browser privacy, instant UI and tray pause propagation, and zero new third-party runtime dependencies.
- **Negative / Trade-offs:** Unpacked Chrome/Edge extension setup requires pasting the 32-character Extension ID once until the extension is published to a store with a fixed ID.
