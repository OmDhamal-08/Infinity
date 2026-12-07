"""PyInstaller entrypoint for the Infinity Python sidecar executable."""

from __future__ import annotations

from infinity.__main__ import run

if __name__ == "__main__":
    run()
