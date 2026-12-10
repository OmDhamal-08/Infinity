"""Per-user Windows Named Pipe server receiving Chrome Native Messaging domain events."""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import sys
import threading
from collections.abc import Callable
from typing import Any

logger = logging.getLogger("infinity.monitoring.pipe_server")

_BUFFER_SIZE = 65536


def build_user_pipe_name() -> str:
    """Derive a deterministic per-user Windows Named Pipe path."""
    identity = _current_user_sid_string()
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    return rf"\\.\pipe\infinity.monitoring.{digest}"


def _current_user_sid_string() -> str:
    if sys.platform != "win32":  # pragma: no cover
        return "non-windows-user"
    try:
        import win32api  # type: ignore[import-untyped]
        import win32security  # type: ignore[import-untyped]

        token = win32security.OpenProcessToken(
            win32api.GetCurrentProcess(),
            win32security.TOKEN_QUERY,
        )
        sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
        return str(win32security.ConvertSidToStringSid(sid))
    except Exception:
        import getpass

        return getpass.getuser()


def _create_current_user_security_attributes() -> Any:
    import ntsecuritycon  # type: ignore[import-untyped]
    import win32api  # type: ignore[import-untyped]
    import win32security  # type: ignore[import-untyped]

    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(),
        win32security.TOKEN_QUERY,
    )
    user_sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
    dacl = win32security.ACL()
    dacl.AddAccessAllowedAce(
        win32security.ACL_REVISION,
        ntsecuritycon.FILE_GENERIC_READ | ntsecuritycon.FILE_GENERIC_WRITE,
        user_sid,
    )
    sd = win32security.SECURITY_DESCRIPTOR()
    sd.SetSecurityDescriptorDacl(1, dacl, 0)
    sa = win32security.SECURITY_ATTRIBUTES()
    sa.SECURITY_DESCRIPTOR = sd
    return sa


class NamedPipeServer:
    """Listens on a current-user-restricted Named Pipe and dispatches JSON messages."""

    def __init__(
        self,
        on_message: Callable[[dict[str, Any]], dict[str, Any]],
        *,
        pipe_name: str | None = None,
    ) -> None:
        self._on_message = on_message
        self._pipe_name = pipe_name or build_user_pipe_name()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def pipe_name(self) -> str:
        return self._pipe_name

    def start(self) -> None:
        if sys.platform != "win32":  # pragma: no cover
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._serve_loop,
                name="infinity-monitoring-pipe",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if sys.platform == "win32":
            # Poke pipe with a quick non-blocking connect so ConnectNamedPipe unblocks cleanly.
            try:
                import win32file  # type: ignore[import-untyped]

                handle = win32file.CreateFile(
                    self._pipe_name,
                    win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                    0,
                    None,
                    win32file.OPEN_EXISTING,
                    0,
                    None,
                )
                win32file.CloseHandle(int(handle))
            except Exception:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    def _serve_loop(self) -> None:  # pragma: no cover
        import pywintypes  # type: ignore[import-untyped]
        import win32file  # type: ignore[import-untyped]
        import win32pipe  # type: ignore[import-untyped]

        sa = _create_current_user_security_attributes()
        while not self._stop_event.is_set():
            pipe = None
            try:
                pipe = win32pipe.CreateNamedPipe(
                    self._pipe_name,
                    win32pipe.PIPE_ACCESS_DUPLEX,
                    win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE | win32pipe.PIPE_WAIT,
                    win32pipe.PIPE_UNLIMITED_INSTANCES,
                    _BUFFER_SIZE,
                    _BUFFER_SIZE,
                    0,
                    sa,
                )
                win32pipe.ConnectNamedPipe(pipe, None)
                if self._stop_event.is_set():
                    break
                worker = threading.Thread(
                    target=self._handle_client,
                    args=(pipe,),
                    name="infinity-monitoring-pipe-client",
                    daemon=True,
                )
                worker.start()
                pipe = None
            except pywintypes.error:
                if not self._stop_event.is_set():
                    logger.debug("Named pipe accept error.", exc_info=True)
            finally:
                if pipe is not None:
                    with contextlib.suppress(Exception):
                        win32file.CloseHandle(pipe)

    def _handle_client(self, pipe: Any) -> None:  # pragma: no cover
        import pywintypes  # type: ignore[import-untyped]
        import win32file  # type: ignore[import-untyped]

        buffer = b""
        try:
            while not self._stop_event.is_set():
                try:
                    _hr, chunk = win32file.ReadFile(pipe, _BUFFER_SIZE)
                except pywintypes.error:
                    break
                if not chunk:
                    break
                buffer += chunk if isinstance(chunk, bytes) else chunk.encode("utf-8")
                while b"\n" in buffer:
                    raw_line, buffer = buffer.split(b"\n", 1)
                    if not raw_line.strip():
                        continue
                    try:
                        payload = json.loads(raw_line.decode("utf-8"))
                        reply = (
                            self._on_message(payload)
                            if isinstance(payload, dict)
                            else {"ok": False, "error": "Expected JSON object."}
                        )
                    except Exception as exc:
                        reply = {"ok": False, "error": str(exc)}
                    encoded = (json.dumps(reply) + "\n").encode("utf-8")
                    win32file.WriteFile(pipe, encoded)
        except Exception:
            logger.debug("Named pipe client handler closed.", exc_info=True)
        finally:
            with contextlib.suppress(Exception):
                win32file.CloseHandle(pipe)
