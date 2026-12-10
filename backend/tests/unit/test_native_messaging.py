"""Unit tests for Chrome Native Messaging framing and HKCU manifest installer."""

from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import pytest

from infinity.monitoring.native_host import (
    read_native_message,
    run_native_host_loop,
    write_native_message,
)
from infinity.monitoring.native_installer import (
    NATIVE_HOST_NAME,
    get_registration_status,
    register_native_host,
    validate_extension_id,
)

pytestmark = pytest.mark.unit


def _frame(payload: dict[str, object]) -> bytes:
    raw = json.dumps(payload).encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def test_native_messaging_stdio_roundtrip() -> None:
    stdin = io.BytesIO(_frame({"type": "domain_heartbeat", "domain": "github.com"}))
    stdout = io.BytesIO()

    received: list[dict[str, object]] = []

    def fake_forward(msg: dict[str, object]) -> dict[str, object]:
        received.append(msg)
        return {"ok": True, "monitoring_active": True}

    rc = run_native_host_loop(stdin=stdin, stdout=stdout, forwarder=fake_forward)
    assert rc == 0
    assert received == [{"type": "domain_heartbeat", "domain": "github.com"}]

    stdout.seek(0)
    reply = read_native_message(stdout)
    assert reply == {"ok": True, "monitoring_active": True}


def test_write_and_read_native_message() -> None:
    buf = io.BytesIO()
    write_native_message(buf, {"hello": "world"})
    buf.seek(0)
    assert read_native_message(buf) == {"hello": "world"}


def test_native_installer_writes_manifest_and_hkcu_keys(tmp_path: Path) -> None:
    ext_id = "abcdefghijklmnopabcdefghijklmnop"
    assert validate_extension_id(ext_id.upper()) == ext_id

    with pytest.raises(ValueError, match="32-character"):
        validate_extension_id("invalid-id")

    registry: dict[str, str] = {}
    manifest = tmp_path / "native" / f"{NATIVE_HOST_NAME}.json"
    launcher = tmp_path / "native" / "launch_native_host.cmd"

    reg = register_native_host(
        ext_id,
        register_chrome=True,
        register_edge=True,
        manifest_path=manifest,
        launcher_path=launcher,
        reg_writer=lambda key, val: registry.__setitem__(key, val),
        reg_reader=lambda key: registry.get(key),
    )

    assert reg.registered is True
    assert reg.chrome_registered is True
    assert reg.edge_registered is True
    assert reg.extension_id == ext_id
    assert manifest.is_file()
    assert launcher.is_file()

    parsed = json.loads(manifest.read_text(encoding="utf-8"))
    assert parsed["name"] == NATIVE_HOST_NAME
    assert parsed["allowed_origins"] == [f"chrome-extension://{ext_id}/"]

    checked = get_registration_status(
        manifest_path=manifest,
        launcher_path=launcher,
        reg_reader=lambda key: registry.get(key),
    )
    assert checked.registered is True
