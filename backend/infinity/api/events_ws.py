"""Authenticated WebSocket event hub bridging synchronous EventBus to UI clients."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from infinity.api.security import is_valid_token
from infinity.core.events import EventBus

logger = logging.getLogger("infinity.api.events_ws")

_AUTH_TIMEOUT_S = 5.0


class EventHub:
    """Broadcasts EventBus notifications to authenticated WebSocket subscribers."""

    def __init__(self, events: EventBus, expected_token: str) -> None:
        self._events = events
        self._expected_token = expected_token
        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: set[WebSocket] = set()
        self._tasks: set[asyncio.Task[None]] = set()
        self._unsubscribe: Callable[[], None] | None = None

    def attach(self, loop: asyncio.AbstractEventLoop) -> None:
        """Bind to the active asyncio loop and begin forwarding EventBus messages."""
        self._loop = loop
        if self._unsubscribe is None:
            self._unsubscribe = self._events.subscribe_all(self._on_bus_event)

    async def close(self) -> None:
        """Unsubscribe from EventBus and disconnect all active WebSocket clients."""
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

        clients = list(self._clients)
        self._clients.clear()
        for ws in clients:
            try:
                await ws.close(code=1001, reason="Server shutting down")
            except Exception:
                logger.debug("Ignoring error closing WebSocket client.", exc_info=True)

    def _on_bus_event(self, event: str, payload: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed() or not self._clients:
            return
        message = {
            "type": event,
            "timestamp": datetime.now(UTC).isoformat(),
            "data": payload,
        }
        try:
            loop.call_soon_threadsafe(self._schedule_broadcast, message)
        except RuntimeError:
            # Event loop already closed during shutdown.
            return

    def _schedule_broadcast(self, message: dict[str, Any]) -> None:
        if not self._clients:
            return
        task = asyncio.create_task(self._broadcast(message))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _broadcast(self, message: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        serialized = json.dumps(message)
        for ws in list(self._clients):
            try:
                await ws.send_text(serialized)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._clients.discard(ws)

    async def handle_connection(
        self,
        websocket: WebSocket,
        snapshot_factory: Callable[[], dict[str, Any]],
    ) -> None:
        """Accept, authenticate via first message, send initial snapshot, and keep alive."""
        await websocket.accept()
        try:
            raw_auth = await asyncio.wait_for(websocket.receive_text(), timeout=_AUTH_TIMEOUT_S)
        except (TimeoutError, WebSocketDisconnect):
            await self._safe_close(websocket, code=4401, reason="Authentication timeout")
            return

        try:
            auth_msg = json.loads(raw_auth)
        except json.JSONDecodeError:
            await self._safe_close(websocket, code=4401, reason="Invalid auth payload")
            return

        if not isinstance(auth_msg, dict) or auth_msg.get("type") != "auth":
            await self._safe_close(websocket, code=4401, reason="Auth message required")
            return

        token = auth_msg.get("token")
        if not isinstance(token, str) or not is_valid_token(token, self._expected_token):
            await self._safe_close(websocket, code=4401, reason="Invalid token")
            return

        self._clients.add(websocket)
        try:
            await websocket.send_json(
                {
                    "type": "auth.ok",
                    "timestamp": datetime.now(UTC).isoformat(),
                    "data": snapshot_factory(),
                }
            )
            while True:
                text = await websocket.receive_text()
                try:
                    incoming = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if isinstance(incoming, dict) and incoming.get("type") == "ping":
                    await websocket.send_json(
                        {"type": "pong", "timestamp": datetime.now(UTC).isoformat()}
                    )
        except WebSocketDisconnect:
            pass
        finally:
            self._clients.discard(websocket)

    @staticmethod
    async def _safe_close(websocket: WebSocket, *, code: int, reason: str) -> None:
        try:
            await websocket.close(code=code, reason=reason)
        except Exception:
            logger.debug("WebSocket already closed.", exc_info=True)
