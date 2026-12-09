# ADR-0006: Gemini Tool Calling, Hybrid Local-First Routing, and Permission Gates

- **Status:** Accepted
- **Date:** 2026-12-09
- **Related Change:** `CHANGE-009`

## Context

Phase 5 introduces natural-language planning and multi-step tool execution via Google Gemini while preserving Infinity's core invariants: offline-first speed for everyday commands, strict allowlisted execution through `ToolRegistry`, zero arbitrary shell execution, credential safety, and explicit confirmation before destructive actions.

## Decision

1. **Hybrid Local-First Routing (`Assistant` + `CommandRouter` + `AgentOrchestrator`):**
   - `Assistant.handle_text()` checks any single active pending confirmation (`"confirm"` / `"cancel"`) first, then runs deterministic `CommandRouter` offline.
   - Only when `CommandRouter` returns `unknown` (or when `TargetResolver` / `open_folder` cannot match a compound/natural-language query) and Gemini is both enabled (`ai.enabled = true`) and configured with an API key does `Assistant` delegate to `AgentOrchestrator`.
   - Common commands (`open notepad`, `what time is it`, `add task ...`, `run placement workspace`) stay zero-latency and work completely offline.
2. **`google-genai` SDK Behind a Thin Provider Protocol (`gemini_client.py`):**
   - Isolate all `google.genai` types (`Client`, `GenerateContentConfig`, `FunctionDeclaration`, `Part.from_function_response`) inside `GoogleGenAIClient` implementing `GeminiProvider`.
   - Generate Gemini function declarations dynamically from `ToolRegistry.tools()` (`name`, `description`, `params_model.model_json_schema()`).
   - Keep `AgentOrchestrator` decoupled from network transport so unit and FastAPI tests run deterministically with a scripted `GeminiProvider` stub.
3. **Allowlist + `PermissionManager` Confirmation Gates (`permissions.py`):**
   - Every AI-proposed tool call must pass `ToolRegistry` existence and Pydantic `params_model` validation before approval or execution.
   - `PermissionManager` supports two user-configurable modes:
     - `"destructive"` (default): pauses before AI-proposed `delete_task`, `create_folder`, and any tool with `requires_confirmation = True`, while letting safe launches and additive task actions run directly.
     - `"all"`: requires confirmation before every AI-proposed tool call.
   - Paused plans store a TTL-bounded `PendingConfirmation` (`180 s`), publish `ai.confirmation_required` over `EventBus`/WebSocket, and resume cleanly when approved via REST (`POST /api/v1/ai/confirmations/{id}/approve`) or spoken/typed `"confirm"`.
   - Explicit deterministic `CommandRouter` commands (`delete task <exact>`) remain direct for Phase 4 backward compatibility.
4. **Windows Credential Manager Storage & Data Minimization (`credentials.py`, `context_builder.py`):**
   - Store the Gemini API key in Windows Credential Manager via `KeyringSecretStore(service_name="Infinity.Gemini")`, never in `config.toml`, `.env`, SQLite, or JSON exports.
   - Require explicit privacy-notice acknowledgment in the UI (`ai.privacy_notice_acknowledged`) before enabling Gemini routing, and include only minimal local catalog names and up to 20 active task summaries in system instructions.

## Alternatives Considered

- **Routing every command through Gemini:** Rejected because it adds unnecessary cloud latency, fails offline, and wastes API quota on deterministic tasks.
- **Unrestricted `automatic_function_calling` inside `google-genai`:** Rejected because `PermissionManager` needs to inspect, validate, and pause destructive tool calls for user approval before execution.
- **Storing the Gemini API key in `config.toml` or `.env`:** Rejected by `docs/security.md` to prevent plaintext credential exposure in backups or exports.

## Consequences

- **Positive:** Everyday commands stay instant and offline; multi-step natural-language plans compose cleanly over existing tools; destructive AI actions cannot run silently without consent; and the entire orchestration layer is testable without live API calls.
- **Negative / Trade-offs:** Multi-turn tool planning adds 1–2 network round-trips when Gemini is invoked, and free-tier Gemini usage remains subject to Google's prompt data policy (disclosed clearly in Settings).
