"""Unit tests for safe Windows file and folder operations."""

from __future__ import annotations

from pathlib import Path

import pytest

from infinity.automation.file_controller import FileController

pytestmark = pytest.mark.unit


def test_file_controller_open_list_and_bookmarks(tmp_path: Path) -> None:
    opened: list[str] = []
    docs = tmp_path / "Documents"
    docs.mkdir()
    sample = docs / "resume.pdf"
    sample.write_text("pdf", encoding="utf-8")
    projects = tmp_path / "Projects"
    projects.mkdir()

    ctrl = FileController(startfile=opened.append, home_dir=tmp_path)

    res_alias = ctrl.open_folder("documents")
    assert res_alias.success is True
    assert opened[-1] == str(docs)

    res_bm = ctrl.open_folder("my projects", bookmarks={"my projects": str(projects)})
    assert res_bm.success is True
    assert opened[-1] == str(projects)

    res_file = ctrl.open_file(str(sample))
    assert res_file.success is True
    assert opened[-1] == str(sample)

    listed = ctrl.list_folder("documents")
    assert listed.success is True
    assert listed.items == ["resume.pdf"]

    missing = ctrl.open_folder(str(tmp_path / "does-not-exist"))
    assert missing.success is False


def test_file_controller_create_folder_blocks_system_paths(tmp_path: Path) -> None:
    ctrl = FileController(startfile=lambda _p: None, home_dir=tmp_path)

    ok = ctrl.create_folder(str(tmp_path / "PlacementPrep" / "Notes"))
    assert ok.success is True
    assert (tmp_path / "PlacementPrep" / "Notes").is_dir()

    blocked = ctrl.create_folder(r"C:\Windows\InfinityTestBlocked")
    assert blocked.success is False
    assert "protected system directory" in blocked.message
