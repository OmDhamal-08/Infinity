"""Unit tests for NVIDIA DLL directory discovery and idempotent registration."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from infinity.voice import cuda_support

pytestmark = pytest.mark.unit


def test_register_nvidia_dll_dirs_discovers_and_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    bin1 = tmp_path / "nvidia" / "cublas" / "bin"
    bin2 = tmp_path / "nvidia" / "cudnn" / "bin"
    bin1.mkdir(parents=True)
    bin2.mkdir(parents=True)

    registered_dlls: list[str] = []
    monkeypatch.setattr(cuda_support, "_REGISTERED_DIRS", set())
    monkeypatch.setattr(cuda_support, "_DLL_HANDLES", [])
    monkeypatch.setattr(
        os,
        "add_dll_directory",
        lambda p: registered_dlls.append(p) or p,
        raising=False,
    )
    monkeypatch.setenv("PATH", "C:\\Windows\\System32")

    first = cuda_support.register_nvidia_dll_dirs(site_roots=[tmp_path])
    assert {p.resolve() for p in first} == {bin1.resolve(), bin2.resolve()}
    assert len(registered_dlls) == 2
    assert str(bin1.resolve()) in os.environ["PATH"]

    second = cuda_support.register_nvidia_dll_dirs(site_roots=[tmp_path])
    assert second == []
    assert len(registered_dlls) == 2
