"""Structured rotating file and console logging setup for Infinity."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from infinity.config.settings import Settings

_LOG_FORMAT = "%(asctime)s %(levelname)-8s [%(name)s] %(message)s"
_MAX_LOG_BYTES = 5 * 1024 * 1024
_BACKUP_COUNT = 5
_OWNED_ATTR = "_infinity_owned"


def configure_logging(settings: Settings) -> logging.Logger:
    """Configure the 'infinity' logger idempotently.

    Privacy invariant: voice transcripts and raw user content must never be
    logged at INFO level or above.
    """
    logger = logging.getLogger("infinity")
    logger.setLevel(getattr(logging, settings.log_level))
    logger.propagate = False

    # Close and remove handlers previously attached by this function so repeated
    # calls (e.g., reloading settings or running tests) never duplicate output.
    for existing in list(logger.handlers):
        if getattr(existing, _OWNED_ATTR, False):
            logger.removeHandler(existing)
            existing.close()

    formatter = logging.Formatter(_LOG_FORMAT)

    settings.resolved_log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        filename=settings.resolved_log_dir / "infinity.log",
        maxBytes=_MAX_LOG_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
        delay=True,
    )
    file_handler.setFormatter(formatter)
    setattr(file_handler, _OWNED_ATTR, True)
    logger.addHandler(file_handler)

    if settings.log_to_console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        setattr(console_handler, _OWNED_ATTR, True)
        logger.addHandler(console_handler)

    return logger
