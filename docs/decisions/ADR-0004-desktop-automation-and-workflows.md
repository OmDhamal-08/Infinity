# ADR-0004: Extended Desktop Automation, Browser Profiles, and Declarative Verified Workflows

- **Status:** Accepted
- **Date:** 2026-12-07
- **Related Change:** `CHANGE-006`

## Context

Phase 3 expands Infinity from single-app launching into a full Windows automation workspace supporting user-managed application registries, on-demand Windows installed-app discovery (`FS-004`), Chrome/Edge profile launching, direct Gmail account shortcuts, safe file/folder operations, and declarative multi-step workflows with per-step verification.

## Decision

1. **Separated, Atomic TOML Automation Configs under `%APPDATA%\Infinity\`:**
   - `apps.toml`: Stores only user-added applications and overrides layered cleanly over packaged `default_apps.toml` via `AppStore` (validating duplicate aliases across defaults + user entries before atomic temp-file + `os.replace()` persistence).
   - `automation.toml`: Persists named Gmail account shortcuts (`browser`, `profile_directory`, `account_index`), Website bookmarks (`name`, `url`, `browser`, `profile_directory`), and Folder bookmarks (`name`, `aliases`, `path`) via `AutomationStore`.
   - `workflows.toml`: Persists declarative `WorkflowDefinition` items via `WorkflowStore` (including a one-click starter `Placement Workspace` template).
2. **Dynamic Live Browser Profile Resolution & Unified Smart Target Resolver:**
   - Read Chrome and Edge `Local State` (`profile.info_cache`) dynamically at runtime (never hardcoding profile names or numbers) so renaming a profile in Chrome or Edge is immediately reflected in Infinity voice/text commands and UI profile dropdowns.
   - Launch Chrome/Edge via non-shell `subprocess.Popen([exe, "--profile-directory=...", *urls])` and Gmail via `https://mail.google.com/mail/u/<N>/` after strict URL scheme validation (`http`/`https` only, blocking `javascript:`, `file://`, and other non-web schemes).
   - Route generic `"open <target>"` commands through `TargetResolver` across apps, folders, website bookmarks, Gmail shortcuts, live Chrome/Edge profiles, and workflows with singular/plural matching and explicit cross-type disambiguation.
3. **Safe Non-Destructive File/Folder Operations & ToolRegistry Seam:**
   - Expose `open_folder`, `open_file`, and `create_folder` as allowlisted `ToolRegistry` tools (`file_tools.py`), blocking folder creation inside protected Windows system roots (`C:\Windows`, `C:\Program Files`, `C:\ProgramData`).
   - Route every workflow step (`open_app`, `open_browser_profile`, `open_gmail`, `open_folder`, `open_file`, `wait`) strictly through `ToolRegistry.invoke()` with per-step verification, duration telemetry, `stop_on_error` support, and real-time `EventBus` -> WebSocket events (`workflow.started`, `workflow.step_completed`, `workflow.completed`).
4. **On-Demand Windows App Discovery (`FS-004`) with Zero New Dependencies:**
   - Discover Start Menu `.lnk` shortcuts via already-installed `pywin32` (`WScript.Shell`) and Store AUMIDs via on-demand `Get-StartApps`, avoiding background polling and avoiding `pywinauto` UI-scraping fragility.

## Alternatives Considered

- **Introducing SQLite early for Phase 3 shortcuts/workflows:** Deferred to Phase 4 so Phase 3 stays lightweight, human-editable, and aligned with the roadmap.
- **Playwright or `pywinauto` for browser/Gmail/app automation:** Rejected due to brittleness, extra dependency overhead, and credential/profile lock conflicts; direct CLI flags + `os.startfile` + `psutil` verification are faster and deterministic.
- **Shell-based workflow scripts (`.bat`/`.ps1`):** Rejected per `docs/security.md` to prevent arbitrary shell execution; typed Pydantic workflow steps executed via `ToolRegistry` keep Phase 5 Gemini tool-calling safe.

## Consequences

- **Positive:** Zero new third-party dependencies, hot-reloading app/workflow registries without restarting the sidecar, live per-step verification UI over WebSocket, and strict security boundaries across URLs, paths, and tools.
- **Negative / Trade-offs:** Does not perform in-page DOM clicks inside websites; browser automation focuses on deterministic profile/tab/workspace launching.
