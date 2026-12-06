"""Shared intent and command result contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class Intent:
    """Structured interpretation produced by a command router."""

    name: str
    slots: dict[str, str] = field(default_factory=dict)
    raw_text: str = ""


@dataclass(frozen=True)
class CommandResult:
    """Outcome of handling a user command."""

    success: bool
    message: str
    intent: str | None = None
    control: Literal["pause", "shutdown"] | None = None
    data: dict[str, Any] = field(default_factory=dict)
