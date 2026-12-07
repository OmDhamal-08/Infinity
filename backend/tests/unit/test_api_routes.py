"""Unit tests for FastAPI HTTP endpoints and BackendRuntime voice/settings lifecycle."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from infinity.api.app import create_app
from infinity.api.runtime import BackendRuntime
from infinity.api.schemas import MicTestResponse
from infinity.api.security import build_allowed_hosts
from infinity.config.settings import Settings, load_settings
from infinity.core.assistant import Assistant
from infinity.core.events import VOICE_STATE_CHANGED, EventBus
from infinity.voice.microphone import AudioInputDevice
from infinity.voice.speech_to_text import Transcription
from infinity.voice.voice_manager import VoiceState

pytestmark = pytest.mark.unit

TOKEN = "phase2-api-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class FakeStt:
    def __init__(self, *, fail_load: bool = False) -> None:
        self._fail_load = fail_load
        self.loaded = False
        self.active_device = "cpu"
        self.active_model_name = "base.en"

    def load(self) -> None:
        if self._fail_load:
            raise RuntimeError("Missing test STT model")
        self.loaded = True


class FakeVoiceManager:
    def __init__(
        self,
        events: EventBus,
        on_transcription: Callable[[Transcription], None],
        on_response: Callable[[str], None],
    ) -> None:
        self._events = events
        self._on_transcription = on_transcription
        self._on_response = on_response
        self._state = VoiceState.STOPPED
        self.ptt_triggered = False

    @property
    def state(self) -> VoiceState:
        return self._state

    def _set(self, new_state: VoiceState) -> None:
        prev = self._state
        self._state = new_state
        self._events.publish(
            VOICE_STATE_CHANGED,
            {"previous": prev.value, "state": new_state.value},
        )

    def start(self) -> None:
        self._set(VoiceState.IDLE)

    def stop(self) -> None:
        self._set(VoiceState.STOPPED)

    def pause(self) -> None:
        self._set(VoiceState.PAUSED)

    def resume(self) -> None:
        self._set(VoiceState.IDLE)

    def trigger_listen(self) -> bool:
        if self._state != VoiceState.IDLE:
            return False
        self.ptt_triggered = True
        return True


def _build_runtime(
    *,
    fail_voice_load: bool = False,
    shutdown_flag: list[bool] | None = None,
) -> tuple[BackendRuntime, dict[str, Any]]:
    holder: dict[str, Any] = {}

    def _voice_factory(
        _settings: Settings,
        _assistant: Assistant,
        events: EventBus,
        on_transcription: Callable[[Transcription], None],
        on_response: Callable[[str], None],
    ) -> tuple[FakeVoiceManager, FakeStt]:
        mgr = FakeVoiceManager(events, on_transcription, on_response)
        stt = FakeStt(fail_load=fail_voice_load)
        holder["manager"] = mgr
        holder["stt"] = stt
        return mgr, stt

    def _fake_devices() -> list[AudioInputDevice]:
        return [
            AudioInputDevice(
                index=1,
                name="Headset Microphone",
                max_input_channels=1,
                default_samplerate=48000.0,
                host_api="Windows WASAPI",
                is_default=True,
            )
        ]

    def _fake_mic_test(_settings: Settings, _dev: int | str | None, _sec: float) -> MicTestResponse:
        return MicTestResponse(
            capture_rate=48000,
            frames_captured=38,
            rms=0.08,
            rms_dbfs=-21.9,
            peak=0.35,
            peak_dbfs=-9.1,
            max_vad_prob=0.92,
            speech_frames=18,
            total_frames=38,
            vad_threshold=0.45,
            transcript="hey infinity what time is it",
            avg_logprob=-0.21,
            no_speech_prob=0.04,
            is_low_confidence=False,
            stt_model="base.en",
            stt_device="cpu",
            warning=None,
        )

    runtime = BackendRuntime(
        load_settings(),
        voice_factory=_voice_factory,
        mic_test_runner=_fake_mic_test,
        device_lister=_fake_devices,
        on_shutdown_requested=(lambda: shutdown_flag.append(True))
        if shutdown_flag is not None
        else None,
    )
    return runtime, holder


def _wait_until(predicate: Callable[[], bool], timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("Condition not met within timeout.")


def test_health_status_apps_and_command_execution() -> None:
    runtime, _ = _build_runtime()
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        health = client.get("/api/v1/health", headers=AUTH)
        assert health.status_code == 200
        assert health.json()["voice_state"] == "standby"

        status_resp = client.get("/api/v1/status", headers=AUTH)
        assert status_resp.status_code == 200
        assert status_resp.json()["voice"]["state"] == "standby"

        apps = client.get("/api/v1/apps", headers=AUTH)
        assert apps.status_code == 200
        assert any(item["name"] == "Notepad" for item in apps.json())

        cmd = client.post("/api/v1/commands", headers=AUTH, json={"text": "what time is it"})
        assert cmd.status_code == 200
        body = cmd.json()
        assert body["success"] is True
        assert body["intent"] == "get_time"

        updated_status = client.get("/api/v1/status", headers=AUTH).json()
        assert len(updated_status["recent_activity"]) == 1
        assert updated_status["recent_activity"][0]["intent"] == "get_time"


def test_voice_lifecycle_and_mic_test_conflict_guard() -> None:
    runtime, holder = _build_runtime()
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        # Mic test works while in standby
        mic_ok = client.post("/api/v1/audio/mic-test", headers=AUTH, json={"seconds": 2.0})
        assert mic_ok.status_code == 200
        assert mic_ok.json()["transcript"] == "hey infinity what time is it"

        # Devices endpoint works
        devices = client.get("/api/v1/audio/devices", headers=AUTH)
        assert devices.status_code == 200
        assert devices.json()[0]["name"] == "Headset Microphone"

        # Start voice
        start_resp = client.post("/api/v1/voice/start", headers=AUTH)
        assert start_resp.status_code == 200
        _wait_until(lambda: runtime.voice_state().state == "idle")
        assert holder["stt"].loaded is True

        # Mic test blocked while voice is active
        mic_busy = client.post("/api/v1/audio/mic-test", headers=AUTH, json={"seconds": 2.0})
        assert mic_busy.status_code == 409

        # PTT triggers cleanly
        ptt = client.post("/api/v1/voice/ptt", headers=AUTH)
        assert ptt.status_code == 200
        assert ptt.json()["accepted"] is True
        assert holder["manager"].ptt_triggered is True

        # Pause & Resume
        assert client.post("/api/v1/voice/pause", headers=AUTH).json()["voice"]["state"] == "paused"
        assert client.post("/api/v1/voice/resume", headers=AUTH).json()["voice"]["state"] == "idle"

        # Stop returns cleanly to standby
        stop = client.post("/api/v1/voice/stop", headers=AUTH)
        assert stop.status_code == 200
        assert stop.json()["voice"]["state"] == "standby"


def test_voice_loader_error_surfaces_cleanly() -> None:
    runtime, _ = _build_runtime(fail_voice_load=True)
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        client.post("/api/v1/voice/start", headers=AUTH)
        _wait_until(lambda: runtime.voice_state().state == "error")
        state = client.get("/api/v1/voice/state", headers=AUTH).json()
        assert state["state"] == "error"
        assert "Missing test STT model" in state["error"]


def test_settings_patch_persists_and_flags_voice_restart() -> None:
    runtime, _ = _build_runtime()
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        initial = client.get("/api/v1/settings", headers=AUTH).json()
        assert initial["desktop"]["auto_start_voice"] is False
        assert initial["desktop"]["theme"] == "dark"

        patched = client.patch(
            "/api/v1/settings",
            headers=AUTH,
            json={
                "desktop": {"theme": "light", "auto_start_voice": True},
                "voice": {"silence_end_ms": 850, "wake_chime_enabled": False},
            },
        )
        assert patched.status_code == 200
        data = patched.json()
        assert data["desktop"]["theme"] == "light"
        assert data["desktop"]["auto_start_voice"] is True
        assert data["voice"]["silence_end_ms"] == 850
        assert data["voice"]["wake_chime_enabled"] is False
        assert data["restart_required_for_voice"] is False


def test_shutdown_endpoint_triggers_callback() -> None:
    flags: list[bool] = []
    runtime, _ = _build_runtime(shutdown_flag=flags)
    app = create_app(runtime, TOKEN, allowed_hosts=build_allowed_hosts(include_testserver=True))

    with TestClient(app) as client:
        resp = client.post("/api/v1/shutdown", headers=AUTH)
        assert resp.status_code == 200
        assert resp.json()["status"] == "shutting_down"
        _wait_until(lambda: bool(flags))
