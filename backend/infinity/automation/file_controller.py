"""Safe, non-destructive Windows file and folder operations."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field

logger = logging.getLogger("infinity.automation.file_controller")

_PROTECTED_SYSTEM_PREFIXES = (
    "c:\\windows",
    "c:\\program files",
    "c:\\program files (x86)",
    "c:\\programdata",
)


class FileOperationResult(BaseModel):
    """Normalized result for safe file and folder automation actions."""

    success: bool
    message: str
    path: str | None = None
    items: list[str] = Field(default_factory=list)


def _default_startfile(target: str) -> None:  # pragma: no cover
    os.startfile(target)  # type: ignore[attr-defined]


def builtin_folder_aliases(home: Path | None = None) -> dict[str, Path]:
    """Return standard Windows user-folder aliases (Desktop, Documents, Downloads, etc.)."""
    base = home if home is not None else Path.home()
    return {
        "home": base,
        "desktop": base / "Desktop",
        "documents": base / "Documents",
        "docs": base / "Documents",
        "downloads": base / "Downloads",
        "pictures": base / "Pictures",
        "music": base / "Music",
        "videos": base / "Videos",
    }


def _is_protected_system_path(path: Path) -> bool:
    normalized = str(path.resolve()).lower().rstrip("\\/")
    for prefix in _PROTECTED_SYSTEM_PREFIXES:
        if normalized == prefix or normalized.startswith(prefix + "\\"):
            return True
    return False


class FileController:
    """Executes validated folder/file opening, listing, and safe folder creation."""

    def __init__(
        self,
        *,
        startfile: Callable[[str], None] = _default_startfile,
        home_dir: Path | None = None,
    ) -> None:
        self._startfile = startfile
        self._home_dir = home_dir

    def resolve_path(
        self,
        name_or_path: str,
        *,
        bookmarks: dict[str, str] | None = None,
    ) -> Path:
        """Resolve a bookmark alias, built-in user folder name, or raw path with env expansion."""
        cleaned = name_or_path.strip().strip('"').strip("'")
        key = " ".join(cleaned.lower().split())

        if bookmarks:
            for bm_key, bm_path in bookmarks.items():
                if bm_key.lower() == key:
                    return Path(os.path.expandvars(bm_path)).expanduser()

        aliases = builtin_folder_aliases(self._home_dir)
        if key in aliases:
            return aliases[key]

        return Path(os.path.expandvars(cleaned)).expanduser()

    def open_folder(
        self,
        name_or_path: str,
        *,
        bookmarks: dict[str, str] | None = None,
    ) -> FileOperationResult:
        """Open an existing folder in Windows File Explorer."""
        target = self.resolve_path(name_or_path, bookmarks=bookmarks)
        if not target.exists():
            return FileOperationResult(
                success=False,
                message=f"Folder not found: {target}",
                path=str(target),
            )
        if not target.is_dir():
            return FileOperationResult(
                success=False,
                message=f"Path is not a folder: {target}",
                path=str(target),
            )
        try:
            self._startfile(str(target))
        except OSError as exc:
            logger.warning("Failed to open folder %s: %s", target, exc)
            return FileOperationResult(
                success=False,
                message=f"Could not open folder {target.name}: {exc}",
                path=str(target),
            )
        return FileOperationResult(
            success=True,
            message=f"Opened folder {target.name or str(target)}.",
            path=str(target),
        )

    def open_file(self, path_str: str) -> FileOperationResult:
        """Open an existing file with its default Windows application."""
        target = self.resolve_path(path_str)
        if not target.exists():
            return FileOperationResult(
                success=False,
                message=f"File not found: {target}",
                path=str(target),
            )
        if not target.is_file():
            return FileOperationResult(
                success=False,
                message=f"Path is not a file: {target}",
                path=str(target),
            )
        try:
            self._startfile(str(target))
        except OSError as exc:
            logger.warning("Failed to open file %s: %s", target, exc)
            return FileOperationResult(
                success=False,
                message=f"Could not open file {target.name}: {exc}",
                path=str(target),
            )
        return FileOperationResult(
            success=True,
            message=f"Opened file {target.name}.",
            path=str(target),
        )

    def create_folder(self, path_str: str) -> FileOperationResult:
        """Create a directory safely outside protected Windows system locations."""
        target = self.resolve_path(path_str)
        if not target.is_absolute():
            base = self._home_dir if self._home_dir is not None else Path.home()
            target = base / target

        if _is_protected_system_path(target):
            return FileOperationResult(
                success=False,
                message=f"Refusing to create folder inside protected system directory: {target}",
                path=str(target),
            )

        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return FileOperationResult(
                success=False,
                message=f"Could not create folder {target}: {exc}",
                path=str(target),
            )
        return FileOperationResult(
            success=True,
            message=f"Created folder {target.name}.",
            path=str(target),
        )

    def list_folder(
        self,
        name_or_path: str,
        *,
        bookmarks: dict[str, str] | None = None,
        limit: int = 50,
    ) -> FileOperationResult:
        """List non-hidden items inside a folder."""
        target = self.resolve_path(name_or_path, bookmarks=bookmarks)
        if not target.is_dir():
            return FileOperationResult(
                success=False,
                message=f"Folder not found: {target}",
                path=str(target),
            )
        try:
            entries = sorted(
                (p.name for p in target.iterdir() if not p.name.startswith(".")),
                key=str.lower,
            )[:limit]
        except OSError as exc:
            return FileOperationResult(
                success=False,
                message=f"Could not read folder {target}: {exc}",
                path=str(target),
            )
        return FileOperationResult(
            success=True,
            message=f"Found {len(entries)} item(s) in {target.name or str(target)}.",
            path=str(target),
            items=entries,
        )
