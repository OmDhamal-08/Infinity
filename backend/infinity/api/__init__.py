"""Local authenticated HTTP and WebSocket API for the Infinity desktop shell."""

from infinity.api.app import create_app, run_server
from infinity.api.runtime import BackendRuntime

__all__ = ["BackendRuntime", "create_app", "run_server"]
