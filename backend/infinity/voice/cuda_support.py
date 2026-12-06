"""Register pip-installed NVIDIA CUDA/cuDNN DLL directories on Windows."""

from __future__ import annotations

import contextlib
import os
import site
import sys
from pathlib import Path

_REGISTERED_DIRS: set[Path] = set()
_DLL_HANDLES: list[object] = []


def _candidate_site_packages(extra_roots: list[Path] | None = None) -> list[Path]:
    roots: list[Path] = []
    if extra_roots is not None:
        roots.extend(extra_roots)
    else:
        roots.append(Path(sys.prefix) / "Lib" / "site-packages")
        with contextlib.suppress(AttributeError):
            roots.extend(Path(p) for p in site.getsitepackages())
    seen: set[Path] = set()
    unique: list[Path] = []
    for root in roots:
        if root not in seen and root.is_dir():
            seen.add(root)
            unique.append(root)
    return unique


def register_nvidia_dll_dirs(site_roots: list[Path] | None = None) -> list[Path]:
    """Discover nvidia/*/bin directories and register them for DLL loading (idempotent)."""
    added: list[Path] = []
    current_path_entries = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    current_path_lower = {p.lower() for p in current_path_entries}

    for root in _candidate_site_packages(site_roots):
        nvidia_root = root / "nvidia"
        if not nvidia_root.is_dir():
            continue
        for pkg_dir in sorted(nvidia_root.iterdir()):
            bin_dir = pkg_dir / "bin"
            if not bin_dir.is_dir():
                continue
            resolved = bin_dir.resolve()
            if resolved not in _REGISTERED_DIRS:
                add_dll = getattr(os, "add_dll_directory", None)
                if add_dll is not None:
                    _DLL_HANDLES.append(add_dll(str(resolved)))
                _REGISTERED_DIRS.add(resolved)
                added.append(resolved)

            resolved_str = str(resolved)
            if resolved_str.lower() not in current_path_lower:
                # CTranslate2 loads cuDNN lazily via PATH on Windows.
                current_path_entries.insert(0, resolved_str)
                current_path_lower.add(resolved_str.lower())

    if added:
        os.environ["PATH"] = os.pathsep.join(current_path_entries)
    return added
