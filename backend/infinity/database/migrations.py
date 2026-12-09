"""Programmatic Alembic migration runner resolving dev and PyInstaller bundle paths."""

from __future__ import annotations

import sys
from pathlib import Path

from alembic.config import Config

from alembic import command


def _resolve_alembic_paths() -> tuple[Path, Path]:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        root = Path(str(meipass))
        ini = root / "alembic.ini"
        script_dir = root / "alembic"
        if ini.exists() and script_dir.is_dir():
            return ini, script_dir

    backend_root = Path(__file__).resolve().parents[2]
    return backend_root / "alembic.ini", backend_root / "alembic"


def run_migrations(db_path: Path) -> None:
    """Ensure the SQLite database directory exists and upgrade schema to head."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    ini_path, script_dir = _resolve_alembic_paths()
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(script_dir))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    command.upgrade(cfg, "head")
