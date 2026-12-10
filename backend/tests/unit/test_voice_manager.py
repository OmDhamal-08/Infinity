"""Unit tests for VoiceManager state machine, self-trigger suppression, and recovery."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest
from numpy.typing import NDArray

from infinity.core.assistant import Assistant
from infinity.core.command_router import CommandRouter
from infinity.core.events import VOICE_STATE_CHANGED, EventBus
from infinity.core.tool_registry import ToolRegistry
from infinity.core.tools.system_tools import GetTimeTool
from infinity.voice.speech_to_text import Transcription
from infinity.voice.vad import SpeechEndpointer
from infinity.voice.voice_manager import VoiceManager, VoiceState

pytestmark = pytest.mark.unit


class _FakeMic:
    def __init__(self) -> None:
        self.cleared = 0
        self.stopped = 0

    def start(self) -> None:
        pass

    def read(self, timeout: float = 0.25) -> NDArray[np.int16] | None:
        del timeout
        return None

    def clear(self) -> None:
        self.cleared += 1

    def stop(self) -> None:
        self.stopped += 1


class _FakeWake:
    def __init__(self) -> None:
        self.should_fire = False
        self.resets = 0

    def process(self, frame: NDArray[np.int16]) -> bool:
        del frame
        if self.should_fire:
            self.should_fire = False
            return True
        return False

    def reset(self) -> None:
        self.resets += 1


class _FakeVad:
    def __init__(self, probs: list[float]) -> None:
        self._probs = probs
        self._idx = 0

    def probability(self, frame: NDArray[np.int16]) -> float:
        del frame
        if self._idx < len(self._probs):
            p = self._probs[self._idx]
            self._idx += 1
            return p
        return 0.0

    def reset(self) -> None:
        self._idx = 0


class _FakeStt:
    def __init__(self, result: Transcription | Exception) -> None:
        self.result = result
        self.last_audio: NDArray[np.int16] | None = None

    def transcribe(self, audio_int16: NDArray[np.int16]) -> Transcription:
        self.last_audio = audio_int16
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class _FakeTts:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.stopped = 0

    def speak(self, text: str) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        self.stopped += 1


def _make_manager(
    vad_probs: list[float],
    stt_result: Transcription | Exception,
) -> tuple[VoiceManager, _FakeMic, _FakeWake, _FakeTts, list[str], list[str]]:
    events = EventBus()
    states: list[str] = []
    events.subscribe(VOICE_STATE_CHANGED, lambda _, d: states.append(d["state"]))

    reg = ToolRegistry()
    reg.register(GetTimeTool(now=lambda: datetime(2026, 12, 6, 14, 15)))
    assistant = Assistant(CommandRouter(), reg, events)

    mic = _FakeMic()
    wake = _FakeWake()
    endpointer = SpeechEndpointer(
        _FakeVad(vad_probs),
        speech_start_ms=80,
        silence_end_ms=160,
        no_speech_timeout_s=0.24,
        frame_ms=80,
    )
    stt = _FakeStt(stt_result)
    tts = _FakeTts()
    chimes: list[str] = []

    mgr = VoiceManager(
        mic=mic,
        wake=wake,
        endpointer=endpointer,
        stt=stt,
        tts=tts,
        assistant=assistant,
        events=events,
        chime=lambda: chimes.append("ding"),
    )
    mgr._set_state(VoiceState.IDLE)
    return mgr, mic, wake, tts, chimes, states


def test_voice_manager_full_happy_path_and_suppression() -> None:
    mgr, mic, wake, tts, chimes, states = _make_manager(
        vad_probs=[0.9, 0.1, 0.1],
        stt_result=Transcription("what time is it", -0.2, 0.05),
    )
    frame = np.zeros(1280, dtype=np.int16)

    wake.should_fire = True
    mgr.run_once(frame)
    assert mgr.state == VoiceState.CAPTURING
    assert chimes == ["ding"]

    mgr.run_once(frame)
    mgr.run_once(frame)
    mgr.run_once(frame)

    assert mgr.state == VoiceState.IDLE
    assert tts.spoken == ["It's 2:15 PM."]
    assert mic.cleared == 1
    assert wake.resets == 1
    assert "transcribing" in states
    assert "processing" in states
    assert "speaking" in states


def test_voice_manager_low_confidence_pause_resume_shutdown_and_error() -> None:
    frame = np.zeros(1280, dtype=np.int16)

    # Low confidence
    mgr, mic, _, tts, _, _ = _make_manager(
        vad_probs=[0.9, 0.1, 0.1],
        stt_result=Transcription("", -2.0, 0.9),
    )
    mgr._set_state(VoiceState.CAPTURING)
    for _ in range(3):
        mgr.run_once(frame)
    assert tts.spoken == ["Sorry, I didn't catch that."]
    assert mgr.state == VoiceState.IDLE
    assert mic.cleared == 1

    # Pause + resume
    mgr_p, _, wake_p, tts_p, _, _ = _make_manager(
        vad_probs=[0.9, 0.1, 0.1],
        stt_result=Transcription("pause listening", -0.2, 0.05),
    )
    mgr_p._set_state(VoiceState.CAPTURING)
    for _ in range(3):
        mgr_p.run_once(frame)
    assert mgr_p.state == VoiceState.PAUSED
    assert tts_p.spoken == ["Pausing listening."]
    wake_p.should_fire = True
    mgr_p.run_once(frame)
    assert mgr_p.state == VoiceState.PAUSED  # ignored while paused
    mgr_p.resume()
    assert mgr_p.state == VoiceState.IDLE

    # Shutdown
    mgr_s, _, _, tts_s, _, _ = _make_manager(
        vad_probs=[0.9, 0.1, 0.1],
        stt_result=Transcription("exit", -0.2, 0.05),
    )
    mgr_s._set_state(VoiceState.CAPTURING)
    for _ in range(3):
        mgr_s.run_once(frame)
    assert mgr_s.state == VoiceState.STOPPED
    assert tts_s.spoken == ["Goodbye."]

    # STT exception recovers cleanly to IDLE
    mgr_e, mic_e, wake_e, _, _, _ = _make_manager(
        vad_probs=[0.9, 0.1, 0.1],
        stt_result=RuntimeError("stt crashed"),
    )
    mgr_e._set_state(VoiceState.CAPTURING)
    for _ in range(3):
        mgr_e.run_once(frame)
    assert mgr_e.state == VoiceState.IDLE
    assert mic_e.cleared == 1
    assert wake_e.resets == 1


def test_voice_manager_ptt_callbacks_and_pre_wake_preroll() -> None:
    events = EventBus()
    reg = ToolRegistry()
    reg.register(GetTimeTool(now=lambda: datetime(2026, 12, 6, 14, 15)))
    assistant = Assistant(CommandRouter(), reg, events)

    seen_transcripts: list[str] = []
    seen_responses: list[str] = []
    stt = _FakeStt(Transcription("what time is it", -0.2, 0.05))
    mic = _FakeMic()
    wake = _FakeWake()
    tts = _FakeTts()

    # Push-to-Talk mode ignores wake word until trigger_listen() is called
    mgr_ptt = VoiceManager(
        mic=mic,
        wake=wake,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
        ),
        stt=stt,
        tts=tts,
        assistant=assistant,
        events=events,
        use_wake_word=False,
        on_transcription=lambda tr: seen_transcripts.append(tr.text),
        on_response=lambda msg: seen_responses.append(msg),
    )
    mgr_ptt._set_state(VoiceState.IDLE)

    frame = np.full(1280, 7, dtype=np.int16)
    wake.should_fire = True
    mgr_ptt.run_once(frame)
    assert mgr_ptt.state == VoiceState.IDLE

    assert mgr_ptt.trigger_listen() is True
    mgr_ptt.run_once(frame)
    assert mgr_ptt.state == VoiceState.CAPTURING
    assert mgr_ptt.trigger_listen() is False

    for _ in range(3):
        mgr_ptt.run_once(frame)
    assert seen_transcripts == ["what time is it"]
    assert seen_responses == ["It's 2:15 PM."]

    # Wake-word mode seeds pre-wake frames into endpointer
    stt_wake = _FakeStt(Transcription("what time is it", -0.2, 0.05))
    wake2 = _FakeWake()
    mgr_wake = VoiceManager(
        mic=_FakeMic(),
        wake=wake2,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
            preroll_frames=6,
        ),
        stt=stt_wake,
        tts=_FakeTts(),
        assistant=assistant,
        events=events,
        wake_preroll_frames=4,
    )
    mgr_wake._set_state(VoiceState.IDLE)
    mgr_wake.run_once(np.full(1280, 42, dtype=np.int16))
    wake2.should_fire = True
    mgr_wake.run_once(np.full(1280, 43, dtype=np.int16))
    for _ in range(3):
        mgr_wake.run_once(np.full(1280, 44, dtype=np.int16))
    assert stt_wake.last_audio is not None
    assert stt_wake.last_audio[0] == 42


def test_voice_manager_stt_keyword_wake_mode() -> None:
    events = EventBus()
    reg = ToolRegistry()
    reg.register(GetTimeTool(now=lambda: datetime(2026, 12, 6, 14, 15)))
    assistant = Assistant(CommandRouter(), reg, events)
    frame = np.zeros(1280, dtype=np.int16)

    # 1. Inline wake + command executes immediately without a second capture
    tts_inline = _FakeTts()
    mgr_inline = VoiceManager(
        mic=_FakeMic(),
        wake=None,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
        ),
        stt=_FakeStt(Transcription("Hey Infinity, what time is it?", -0.2, 0.05)),
        tts=tts_inline,
        assistant=assistant,
        events=events,
    )
    mgr_inline._set_state(VoiceState.IDLE)
    for _ in range(3):
        mgr_inline.run_once(frame)
    assert tts_inline.spoken == ["It's 2:15 PM."]
    assert mgr_inline.state == VoiceState.IDLE

    # 2. Wake-only utterance chimes and enters CAPTURING for follow-up command
    chimes: list[str] = []
    tts_followup = _FakeTts()
    stt_seq = iter(
        [
            Transcription("Hey Infinity", -0.2, 0.05),
            Transcription("what time is it", -0.2, 0.05),
        ]
    )

    class _SeqStt:
        def transcribe(self, audio_int16: NDArray[np.int16]) -> Transcription:
            del audio_int16
            return next(stt_seq)

    mgr_followup = VoiceManager(
        mic=_FakeMic(),
        wake=None,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
        ),
        stt=_SeqStt(),
        tts=tts_followup,
        assistant=assistant,
        events=events,
        chime=lambda: chimes.append("ding"),
    )
    mgr_followup._set_state(VoiceState.IDLE)
    for _ in range(3):
        mgr_followup.run_once(frame)
    assert mgr_followup.state == VoiceState.CAPTURING
    assert chimes == ["ding"]
    for _ in range(3):
        mgr_followup.run_once(frame)
    assert tts_followup.spoken == ["It's 2:15 PM."]
    assert mgr_followup.state == VoiceState.IDLE

    # 3. Non-wake chatter and low-confidence audio are silently ignored
    tts_ignore = _FakeTts()
    mgr_ignore = VoiceManager(
        mic=_FakeMic(),
        wake=None,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
        ),
        stt=_FakeStt(Transcription("just talking to a friend", -0.2, 0.05)),
        tts=tts_ignore,
        assistant=assistant,
        events=events,
    )
    mgr_ignore._set_state(VoiceState.IDLE)
    for _ in range(3):
        mgr_ignore.run_once(frame)
    assert tts_ignore.spoken == []
    assert mgr_ignore.state == VoiceState.IDLE

    # 4. Soft-H "A Infinity." wakes up, stray "Hey." stays in CAPTURING, then command executes
    tts_stray = _FakeTts()
    stt_stray_seq = iter(
        [
            Transcription("A Infinity.", -0.65, 0.0),
            Transcription("Hey.", -0.90, 0.0),
            Transcription("Can you tell the time?", -0.22, 0.0),
        ]
    )

    class _StraySeqStt:
        def transcribe(self, audio_int16: NDArray[np.int16]) -> Transcription:
            del audio_int16
            return next(stt_stray_seq)

    mgr_stray = VoiceManager(
        mic=_FakeMic(),
        wake=None,
        endpointer=SpeechEndpointer(
            _FakeVad([0.9, 0.1, 0.1]),
            speech_start_ms=80,
            silence_end_ms=160,
            frame_ms=80,
        ),
        stt=_StraySeqStt(),
        tts=tts_stray,
        assistant=assistant,
        events=events,
    )
    mgr_stray._set_state(VoiceState.IDLE)
    for _ in range(3):
        mgr_stray.run_once(frame)
    assert mgr_stray.state == VoiceState.CAPTURING

    # Stray "Hey." keeps CAPTURING without speaking an error
    for _ in range(3):
        mgr_stray.run_once(frame)
    assert mgr_stray.state == VoiceState.CAPTURING
    assert tts_stray.spoken == []

    # Follow-up command succeeds
    for _ in range(3):
        mgr_stray.run_once(frame)
    assert tts_stray.spoken == ["It's 2:15 PM."]
    assert mgr_stray.state == VoiceState.IDLE


def test_stt_wake_mode_accepts_bare_confirm_when_confirmation_pending() -> None:
    from infinity.core.intents import CommandResult

    class _ConfirmAssistant:
        def __init__(self) -> None:
            self.pending = True
            self.handled: list[str] = []

        def is_pending_confirmation_reply(self, text: str) -> bool:
            return self.pending and text.strip().lower().rstrip(".") == "confirm"

        def handle_text(self, text: str) -> CommandResult:
            self.handled.append(text)
            self.pending = False
            return CommandResult(success=True, message="Confirmed.", intent="ai_agent")

    assistant = _ConfirmAssistant()
    endpointer = SpeechEndpointer(
        vad=_FakeVad([0.9, 0.9, 0.1, 0.1]),
        speech_start_ms=160,
        silence_end_ms=160,
    )
    tts = _FakeTts()
    mgr = VoiceManager(
        mic=_FakeMic(),
        wake=None,
        endpointer=endpointer,
        stt=_FakeStt(Transcription(text="Confirm.", avg_logprob=-0.2, no_speech_prob=0.05)),
        tts=tts,
        assistant=assistant,  # type: ignore[arg-type]
        events=EventBus(),
        use_wake_word=True,
    )
    mgr._set_state(VoiceState.IDLE)
    frame = np.zeros(1280, dtype=np.int16)
    for _ in range(4):
        mgr.run_once(frame)

    assert assistant.handled == ["Confirm."]
    assert tts.spoken == ["Confirmed."]
