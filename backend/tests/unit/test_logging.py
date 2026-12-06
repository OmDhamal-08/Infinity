"""Unit tests for idempotent rotating file and console logging configuration."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

import pytest

from infinity.config.settings import load_settings
from infinity.utils.logging import configure_logging

pytestmark = pytest.mark.unit


def _cleanup_logger(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_configure_logging_writes_file_and_applies_level() -> None:
    settings = load_settings(log_level="DEBUG", log_to_console=True)
    logger = configure_logging(settings)
    try:
        assert logger.level == logging.DEBUG
        assert logger.propagate is False

        logger.info("phase0 smoke message")
        for handler in logger.handlers:
            handler.flush()

        log_file = settings.resolved_log_dir / "infinity.log"
        assert log_file.exists()
        assert "phase0 smoke message" in log_file.read_text(encoding="utf-8")
    finally:
        _cleanup_logger(logger)


def test_configure_logging_is_idempotent() -> None:
    settings = load_settings(log_to_console=True)
    logger = configure_logging(settings)
    try:
        assert len(logger.handlers) == 2
        configure_logging(settings)
        assert len(logger.handlers) == 2
    finally:
        _cleanup_logger(logger)


def test_configure_logging_omits_console_when_disabled() -> None:
    settings = load_settings(log_to_console=False)
    logger = configure_logging(settings)
    try:
        assert len(logger.handlers) == 1
        assert isinstance(logger.handlers[0], RotatingFileHandler)
    finally:
        _cleanup_logger(logger)
