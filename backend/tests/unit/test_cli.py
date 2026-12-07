"""Unit tests for the Infinity backend CLI entrypoint."""

from __future__ import annotations

import builtins
import logging
from pathlib import Path

import pytest

from infinity import APP_NAME, __version__
from infinity.__main__ import _parse_device_arg, main

pytestmark = pytest.mark.unit


def _close_infinity_handlers() -> None:
    logger = logging.getLogger("infinity")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert f"{APP_NAME} {__version__}" in captured.out


def test_cli_no_subcommand_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main([])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "info" in captured.out
    assert "voice" in captured.out
    assert "mic-test" in captured.out


def test_parse_device_arg() -> None:
    assert _parse_device_arg(None) is None
    assert _parse_device_arg("  ") is None
    assert _parse_device_arg("15") == 15
    assert _parse_device_arg("Headset") == "Headset"


def test_cli_info_prints_resolved_paths(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    try:
        exit_code = main(["info"])
    finally:
        _close_infinity_handlers()

    assert exit_code == 0
    captured = capsys.readouterr()
    expected_data = str(tmp_path / "local" / APP_NAME)
    assert expected_data in captured.out
    assert "not found, using defaults" in captured.out
    assert "Wake word" in captured.out
    assert (tmp_path / "local" / APP_NAME / "logs").is_dir()


def test_cli_info_invalid_env_returns_exit_code_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("INFINITY_LOG_LEVEL", "LOUD")

    exit_code = main(["info"])

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "log_level" in captured.err


def test_cli_models_status(capsys: pytest.CaptureFixture[str]) -> None:
    try:
        exit_code = main(["models", "status"])
    finally:
        _close_infinity_handlers()

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "MISSING" in captured.out


def test_cli_text_repl(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    responses = iter(["what time is it"])

    def fake_input(prompt: str = "") -> str:
        del prompt
        try:
            return next(responses)
        except StopIteration as exc:
            raise EOFError from exc

    monkeypatch.setattr(builtins, "input", fake_input)
    try:
        exit_code = main(["text"])
    finally:
        _close_infinity_handlers()

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "infinity> It's " in captured.out


def test_cli_serve_missing_token_returns_exit_code_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    try:
        exit_code = main(["serve"])
    finally:
        _close_infinity_handlers()

    assert exit_code == 2
    captured = capsys.readouterr()
    assert "token" in captured.err.lower()
