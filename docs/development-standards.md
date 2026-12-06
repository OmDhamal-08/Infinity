# Development Standards

## 1. Code Quality

### Python (Backend)
- **Version:** Python 3.11 (`requires-python = ">=3.11,<3.13"`).
- **Formatting & Linting:** `ruff check .` and `ruff format --check .` (line length 100, rules `E, F, W, I, B, UP, N, SIM, RUF, PT`).
- **Static Typing:** `pyright` in `standard` mode. All functions and methods must include type hints.
- **Design Principles:**
  - Keep business logic separate from UI, transport (CLI/API), and persistence.
  - Avoid global mutable singletons and import-time side effects (no file/directory creation or network calls on import).
  - Inject configuration/dependencies explicitly so modules remain independently testable.
  - Handle exceptions explicitly; never swallow errors silently.
  - Write comments only to explain *why* a non-obvious decision or invariant exists.

### TypeScript / React (Desktop UI, starting Phase 2)
- TypeScript `strict` mode enabled.
- No business logic in React components; keep UI focused on rendering and calling typed backend clients.
- Follow the solid-color, restrained desktop design rules (no neon accents, glowing borders, or excessive gradients/glassmorphism).

## 2. Git Workflow

- **Default branch:** `main` (always kept green and reviewable).
- **Feature branches:** `feature/<phase>-<topic>` (for example, `feature/phase0-project-setup`, `feature/phase1-voice-foundation`).
- **Commit style:** Conventional Commits (`feat(...)`, `fix(...)`, `chore(...)`, `docs(...)`, `test(...)`), referencing the Change ID when applicable.
- **Merging:** Do not merge unverified work directly into `main`; review changes and pass all quality checks first.
- **Never commit:** `.env`, secrets/API keys, `.venv/`, `*.db`, logs, downloaded models, `node_modules/`, or `desktop/src-tauri/target/`.

## 3. Testing Conventions

- Run the full check suite before committing: `.\scripts\check.ps1`.
- **Pytest markers** (`--strict-markers` enforced):
  - `unit`: fast, isolated tests with no external I/O or hardware.
  - `integration`: tests combining multiple internal modules.
  - `hardware`: tests requiring microphone/speakers or live Windows audio hardware (excluded in CI via `-m "not hardware"`).
- Target at least **90% test coverage** on core backend modules.

## 4. Dependency Policy

- Do not add dependencies speculatively for future phases.
- Pin compatible version ranges in `backend/pyproject.toml`.
- Document the rationale, alternatives, and license implications of every major dependency in `ARCHITECTURE.md` and `docs/decisions/`.

## 5. Documentation Synchronization

Every meaningful change must keep the three canonical root documents synchronized:
1. `PROJECT_EXPLANATION.md` — whenever features, workflows, or status change.
2. `ARCHITECTURE.md` — whenever module boundaries, technical decisions, or trade-offs change.
3. `CHANGELOG.md` — append a new `CHANGE-NNN` entry with actual files affected and real test results.
