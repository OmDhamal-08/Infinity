# ADR-0005: Local-First SQLite Storage, Alembic Migrations, and Supabase Outbox Sync

- **Status:** Accepted
- **Date:** 2026-12-08
- **Related Change:** `CHANGE-008`

## Context

Phase 4 adds persistent task management (`todo` / `in_progress` / `done`, priorities, categories, deadlines, time estimates, completion summaries) and optional cloud synchronization with Supabase while keeping Infinity offline-first, fast at startup, and compliant with strict local privacy rules (`docs/security.md`).

## Decision

1. **Local SQLite (`infinity.db`) with SQLAlchemy 2 + Alembic Migrations:**
   - Store structured tasks and sync queue metadata in `%LOCALAPPDATA%\Infinity\infinity.db` with `WAL` journaling, `foreign_keys=ON`, and `busy_timeout=5000` configured on connect.
   - Manage schema evolution strictly through programmatic Alembic migrations (`backend/infinity/database/migrations.py`, `backend/alembic/versions/`) executed inside `DatabaseManager.__init__`, bundling `alembic.ini` and `alembic/` into the PyInstaller sidecar.
   - Represent task deletions with `deleted_at` soft-delete tombstones and a monotonic `sync_version` counter so multi-device sync converges cleanly without resurrecting deleted rows.
2. **Transactional Outbox (`sync_outbox` + `sync_state`) Instead of Direct Dual-Writes:**
   - Record pending sync mutations (`upsert` / `delete`) in `sync_outbox` inside the exact SQLite transaction that creates, updates, or soft-deletes a task (coalescing repeated pending mutations for the same task ID).
   - Store only the remote sync cursor (`last_pulled_at`, `last_sync_at`) and non-secret identity metadata (`user_id`, `user_email`) in `sync_state`.
   - When connectivity is unavailable or Supabase returns transient errors, keep mutations in `sync_outbox` with exponential retry backoff (`30s * 2^attempts`, capped at `900s`) and drain automatically when connectivity returns.
3. **Minimal `httpx` Supabase Client + Keyring Credential Storage:**
   - Communicate directly with Supabase GoTrue (`/auth/v1/*`) and PostgREST (`/rest/v1/tasks`) via `httpx` (already a project dependency) rather than pulling in `supabase-py` and its heavy realtime/storage transitive dependencies.
   - Enforce Supabase Auth + Postgres Row Level Security (`supabase/migrations/001_initial_rls.sql`) and HTTPS project URLs (`http://localhost` allowed only for local testing). Never embed a Supabase service-role key anywhere in client code or config.
   - Store OAuth access and refresh tokens exclusively in Windows Credential Manager via `keyring` (`KeyringSecretStore`), keeping `MemorySecretStore` for isolated unit/API tests.
4. **Domain Service + Allowlisted Tools + User Data Controls:**
   - Encapsulate validation, completion `%` / overdue summaries, and `tasks.updated` event publishing inside `TaskService` (`infinity.productivity.task_service`).
   - Expose `create_task`, `list_tasks`, `complete_task`, and `delete_task` through allowlisted `ToolRegistry` tools (`task_tools.py`), deterministic offline `CommandRouter` patterns, REST/WebSocket endpoints, and a dedicated **Tasks** screen plus **Sync & Data** settings tab with JSON export (credentials scrubbed) and confirmed local task purge.

## Alternatives Considered

- **Official `supabase-py` SDK:** Rejected to avoid extra transitive dependencies in the PyInstaller `--onedir` bundle; a 220-line typed `httpx` client is straightforward to test with `httpx.MockTransport`.
- **Direct synchronous HTTP writes to Supabase on each task edit:** Rejected because offline edits would fail or block local UI actions; transactional SQLite outbox writes guarantee zero data loss offline.
- **SQLite raw `sqlite3` SQL without ORM/Alembic:** Rejected because upcoming Phases 6–8 add activity logs, focus sessions, and wellness records requiring structured schema migrations.

## Consequences

- **Positive:** Local task reads/writes are instant offline, sidecar upgrades migrate `%LOCALAPPDATA%\Infinity\infinity.db` cleanly, cloud sync recovers cleanly after outages, and zero credentials touch `config.toml`, SQLite, or logs.
- **Negative / Trade-offs:** Conflict resolution uses timestamp-ordered last-write-wins (`updated_at`), which is appropriate for single-user personal productivity but not intended for real-time collaborative text editing.
