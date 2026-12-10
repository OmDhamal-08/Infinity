"""Chrome Native Messaging stdio bridge forwarding domain events over Named Pipe."""

from __future__ import annotations

import json
import struct
import sys
from collections.abc import Callable
from typing import Any, BinaryIO

from infinity.monitoring.pipe_server import build_user_pipe_name

_MAX_MESSAGE_BYTES = 1024 * 1024


def read_native_message(stream: BinaryIO) -> dict[str, Any] | None:
    """Read one 4-byte length-prefixed JSON object from Chrome Native Messaging stdin."""
    header = stream.read(4)
    if not header:
        return None
    if len(header) < 4:
        return None
    (length,) = struct.unpack("<I", header)
    if length == 0 or length > _MAX_MESSAGE_BYTES:
        raise ValueError(f"Invalid native message length: {length}.")
    raw = stream.read(length)
    if len(raw) < length:
        return None
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("Native message payload must be a JSON object.")
    return parsed


def write_native_message(stream: BinaryIO, payload: dict[str, Any]) -> None:
    """Write one 4-byte length-prefixed JSON object to Chrome Native Messaging stdout."""
    encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    stream.write(struct.pack("<I", len(encoded)))
    stream.write(encoded)
    stream.flush()


class PipeForwarder:
    """Maintains a lazily opened Named Pipe connection to the active Infinity backend."""

    def __init__(self, pipe_name: str | None = None) -> None:
        self._pipe_name = pipe_name or build_user_pipe_name()
        self._handle: Any = None

    def _close_handle(self) -> None:
        if self._handle is not None:
            try:
                import win32file  # type: ignore[import-untyped]

                win32file.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None

    def _ensure_connected(self) -> bool:
        if self._handle is not None:
            return True
        if sys.platform != "win32":  # pragma: no cover
            return False
        try:
            import win32file  # type: ignore[import-untyped]

            self._handle = win32file.CreateFile(
                self._pipe_name,
                win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None,
            )
            return True
        except Exception:
            self._handle = None
            return False

    def send(self, payload: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(2):
            if not self._ensure_connected():
                return {
                    "ok": False,
                    "monitoring_active": False,
                    "reason": "infinity_not_running",
                }
            try:
                import win32file  # type: ignore[import-untyped]

                line = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
                win32file.WriteFile(self._handle, line)
                buf = b""
                while b"\n" not in buf:
                    _hr, chunk = win32file.ReadFile(self._handle, 4096)
                    if not chunk:
                        raise OSError("Named pipe closed by backend.")
                    buf += chunk if isinstance(chunk, bytes) else chunk.encode("utf-8")
                reply_line = buf.split(b"\n", 1)[0].decode("utf-8")
                parsed = json.loads(reply_line)
                return parsed if isinstance(parsed, dict) else {"ok": False}
            except Exception:
                self._close_handle()
                if attempt == 1:
                    return {
                        "ok": False,
                        "monitoring_active": False,
                        "reason": "infinity_not_running",
                    }
        return {"ok": False, "monitoring_active": False, "reason": "infinity_not_running"}

    def close(self) -> None:
        self._close_handle()


def run_native_host_loop(
    *,
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
    forwarder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> int:
    """Process Native Messaging requests until Chrome closes stdin."""
    in_stream = stdin if stdin is not None else sys.stdin.buffer
    out_stream = stdout if stdout is not None else sys.stdout.buffer
    pipe = PipeForwarder() if forwarder is None else None
    send_fn = forwarder if forwarder is not None else pipe.send  # type: ignore[union-attr]

    try:
        while True:
            try:
                msg = read_native_message(in_stream)
            except ValueError as exc:
                write_native_message(out_stream, {"ok": False, "error": str(exc)})
                continue
            if msg is None:
                break
            reply = send_fn(msg)
            write_native_message(out_stream, reply)
    finally:
        if pipe is not None:
            pipe.close()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(run_native_host_loop())
