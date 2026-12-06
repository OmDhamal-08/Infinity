# Security and Privacy Model

This document summarizes the security and privacy controls designed into Infinity from Phase 0 onward.

## 1. Secrets Management
- **No secrets in `.env` or source code:** `.env` is reserved strictly for non-secret local runtime overrides (`INFINITY_ENVIRONMENT`, `INFINITY_LOG_LEVEL`, etc.).
- **Windows Credential Manager (Phase 5):** User-provided Gemini API keys and Supabase session tokens will be stored in Windows Credential Manager via `keyring`, never in plaintext config files or frontend storage.
- **No privileged cloud keys in client:** Supabase service-role keys never ship with the desktop application.

## 2. Local Frontend-to-Backend API (Phase 2)
- Bind strictly to `127.0.0.1` on an ephemeral (random) port.
- Tauri generates a per-launch cryptographic bearer token and passes it to the Python sidecar; every HTTP/WebSocket request must authenticate with it.
- Validate the `Host` header to mitigate DNS-rebinding attacks.
- Restrict CORS strictly to the Tauri application origin (never `*`).

## 3. Controlled AI & Automation Safety (Phases 1, 3, 5)
- **Allowlisted Tool Registry:** Gemini can only request structured tool calls registered in `ToolRegistry`.
- **Schema Validation & Permissions:** Every tool call is validated with Pydantic and checked by `PermissionManager`.
- **No Arbitrary Shell Tool:** Neither Gemini nor the automation engine exposes an unrestricted shell execution tool. Process launches use `subprocess.Popen([...])` with `shell=False`.
- **Explicit Confirmations:** Potentially destructive or external actions (deleting files, sending emails, closing unsaved apps, modifying system settings) require explicit user confirmation.

## 4. Monitoring & Voice Privacy Defaults (Phases 1, 6, 7)
- **No hidden surveillance:** Monitoring requires explicit user consent on first setup and provides an accessible pause control (UI + system tray).
- **No keystroke capture:** Idle detection uses Win32 `GetLastInputInfo` (elapsed time since last input only).
- **No continuous screenshots or audio recording:** Wake-word audio is processed in memory and discarded; speech audio stays in memory during transcription with no temporary audio files written to disk.
- **Log hygiene:** Voice transcripts and raw user content must never be logged at `INFO` level or above.
- **Website tracking scope (Phase 6):** The optional Chrome MV3 extension tracks only active domain and duration (no page contents, incognito disabled by default) and should communicate via Chrome Native Messaging rather than an unauthenticated localhost port.

## 5. Cloud & AI Data Minimization (Phases 4, 5)
- Detailed application and website activity logs stay in local SQLite by default.
- Supabase sync is optional, requires Supabase Auth for per-user Row Level Security (RLS), and syncs only selected entities (tasks, preferences, workflows, high-level summaries).
- Only minimal context is sent to Gemini when invoked. The UI will clearly inform users that Google's Gemini free tier may use submitted prompts to improve Google products.
- Users will have local data export and deletion controls (Phase 4).
