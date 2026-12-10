"""Command-line entrypoint for the Infinity backend."""

from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np
from pydantic import ValidationError

from infinity import APP_NAME, __version__
from infinity.api.app import run_server
from infinity.automation.app_registry import AppRegistryError, load_app_registry
from infinity.config.paths import resolve_config_file
from infinity.config.settings import Settings, ensure_directories, load_settings
from infinity.core.bootstrap import build_assistant, build_voice_manager
from infinity.core.events import VOICE_STATE_CHANGED, VOICE_WAKE_DETECTED
from infinity.utils.logging import configure_logging
from infinity.voice.microphone import (
    MicrophoneError,
    MicrophoneStream,
    list_input_devices,
    measure_audio_levels,
)
from infinity.voice.model_manager import ModelManager, ModelNotFoundError
from infinity.voice.speech_to_text import (
    SpeechToText,
    Transcription,
    build_initial_prompt,
    resolve_device,
    resolve_stt_model_name,
)
from infinity.voice.text_to_speech import create_tts
from infinity.voice.vad import SileroVad
from infinity.voice.voice_manager import VoiceState


def _parse_device_arg(raw: str | None) -> int | str | None:
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    if stripped.isdigit():
        return int(stripped)
    return stripped


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="infinity",
        description="Infinity local backend CLI.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("info", help="Display resolved configuration and local paths.")
    subparsers.add_parser("devices", help="List available audio input devices.")

    models_parser = subparsers.add_parser("models", help="Manage local voice models.")
    models_sub = models_parser.add_subparsers(dest="models_action")
    models_sub.add_parser("status", help="Show whether required voice models are downloaded.")
    models_sub.add_parser("download", help="Download required local voice models.")

    text_parser = subparsers.add_parser("text", help="Run interactive text command REPL.")
    text_parser.add_argument("--speak", action="store_true", help="Speak responses via TTS.")

    voice_parser = subparsers.add_parser("voice", help="Run continuous wake-word voice assistant.")
    voice_parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Input device index or substring (overrides config).",
    )
    voice_parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print live transcripts and STT confidence metrics to the terminal.",
    )
    voice_parser.add_argument(
        "--ptt",
        action="store_true",
        help="Push-to-Talk mode: press Enter to speak a command without saying the wake word.",
    )

    mic_parser = subparsers.add_parser(
        "mic-test",
        help="Record a short microphone sample to verify audio level, VAD, and STT.",
    )
    mic_parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Input device index or substring (overrides config).",
    )
    mic_parser.add_argument(
        "--seconds",
        type=float,
        default=3.0,
        help="Recording duration in seconds (default: 3.0).",
    )

    serve_parser = subparsers.add_parser(
        "serve",
        help="Run the authenticated local FastAPI sidecar server for the desktop app.",
    )
    serve_parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Bind host (restricted to 127.0.0.1).",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="Bind port (0 selects an ephemeral free port).",
    )
    serve_parser.add_argument(
        "--token-stdin",
        action="store_true",
        help="Read per-launch bearer token from the first line of stdin.",
    )
    serve_parser.add_argument(
        "--no-console-log",
        action="store_true",
        help="Disable console log output so stdout stays clean for the sidecar handshake.",
    )
    subparsers.add_parser(
        "native-host",
        help="Run Chrome Native Messaging stdio bridge for browser domain events.",
    )
    return parser


def _format_validation_error(exc: ValidationError) -> str:
    lines = ["Configuration error:"]
    for err in exc.errors():
        field = ".".join(str(part) for part in err.get("loc", ())) or "<root>"
        msg = err.get("msg", "invalid value")
        lines.append(f"  - {field}: {msg}")
    return "\n".join(lines)


def _cmd_info(settings: Settings) -> int:
    config_path = resolve_config_file()
    if config_path.exists():
        config_status = str(config_path)
    else:
        config_status = f"{config_path} (not found, using defaults)"

    device, compute = resolve_device(settings.voice.stt_device)
    stt_model = resolve_stt_model_name(settings.voice)

    print(f"Application : {APP_NAME} {__version__}")
    print(f"Environment : {settings.environment}")
    print(f"Log level   : {settings.log_level}")
    print(f"Config file : {config_status}")
    print(f"Apps file   : {settings.resolved_apps_file}")
    print(f"Data dir    : {settings.resolved_data_dir}")
    print(f"Log dir     : {settings.resolved_log_dir}")
    print(f"Model dir   : {settings.resolved_model_dir}")
    if settings.voice.wake_word_engine == "stt":
        wake_summary = "stt (Hey Infinity / Infinity)"
    else:
        wake_summary = (
            f"openwakeword:{settings.voice.wake_word_model} "
            f"(threshold={settings.voice.wake_word_threshold})"
        )
    print(f"Wake word   : {wake_summary}")
    print(f"STT         : {stt_model} on {device} ({compute})")
    print(f"TTS         : {settings.voice.tts_engine} ({settings.voice.piper_voice})")
    return 0


def _cmd_devices() -> int:  # pragma: no cover
    devices = list_input_devices()
    if not devices:
        print("No audio input devices found.")
        return 0
    for dev in devices:
        rate = int(dev.default_samplerate)
        marker = "*" if dev.is_default else " "
        host = f" [{dev.host_api}]" if dev.host_api else ""
        print(
            f"{marker}[{dev.index}] {dev.name}{host} "
            f"(channels={dev.max_input_channels}, rate={rate} Hz)"
        )
    print("(* = Windows default input device)")
    return 0


def _cmd_models(settings: Settings, action: str | None) -> int:
    manager = ModelManager(settings.resolved_model_dir)
    stt_model = resolve_stt_model_name(settings.voice)

    if action == "download":  # pragma: no cover
        print(f"Downloading models to {settings.resolved_model_dir}...")
        if settings.voice.wake_word_engine == "openwakeword":
            manager.ensure_wake_word(settings.voice.wake_word_model)
        else:
            manager.ensure_vad()
        manager.ensure_whisper(stt_model)
        if settings.voice.tts_engine == "piper":
            manager.ensure_piper_voice(settings.voice.piper_voice)
        print("Model download complete.")

    statuses = manager.status(
        wake_word=settings.voice.wake_word_model,
        wake_word_engine=settings.voice.wake_word_engine,
        whisper_model=stt_model,
        piper_voice=settings.voice.piper_voice,
    )
    for name, present in statuses.items():
        label = "OK" if present else "MISSING"
        print(f"  {name:<30} {label}")
    return 0


def _cmd_text(settings: Settings, *, speak: bool) -> int:
    assistant, _ = build_assistant(settings)
    tts = create_tts(settings.voice, ModelManager(settings.resolved_model_dir)) if speak else None
    is_tty = sys.stdin.isatty()

    while True:
        try:
            line = input("you> " if is_tty else "")
        except (EOFError, KeyboardInterrupt):
            break

        if not line.strip() and not is_tty:
            continue

        result = assistant.handle_text(line)
        print(f"infinity> {result.message}")
        if tts is not None:  # pragma: no cover
            tts.speak(result.message)
        if result.control == "shutdown":
            break
    return 0


def _cmd_voice(
    settings: Settings,
    *,
    device: str | None = None,
    verbose: bool = False,
    ptt: bool = False,
) -> int:  # pragma: no cover
    parsed_device = _parse_device_arg(device)
    if parsed_device is not None:
        settings = settings.model_copy(
            update={"voice": settings.voice.model_copy(update={"input_device": parsed_device})}
        )

    def _on_transcription(tr: Transcription) -> None:
        if verbose:
            verdict = "rejected: low confidence" if tr.is_low_confidence else "accepted"
            print(
                f"[heard] {tr.text!r} "
                f"(logprob={tr.avg_logprob:.2f}, no_speech={tr.no_speech_prob:.2f}, {verdict})",
                flush=True,
            )

    def _on_response(message: str) -> None:
        print(f"infinity> {message}", flush=True)

    assistant, events = build_assistant(settings)
    events.subscribe(
        VOICE_WAKE_DETECTED,
        lambda _evt, _data: print("[wake detected] Listening...", flush=True),
    )

    def _on_state(_evt: str, data: dict[str, object]) -> None:
        state = str(data.get("state", ""))
        prev = str(data.get("previous", ""))
        if state == "transcribing" and (prev == "capturing" or verbose):
            print("[transcribing...]", flush=True)
        elif state == "idle" and prev == "capturing":
            print("[timeout] No speech detected.", flush=True)
        elif state == "paused":
            print("[paused] Listening paused.", flush=True)

    events.subscribe(VOICE_STATE_CHANGED, _on_state)

    manager, stt = build_voice_manager(
        settings,
        assistant,
        events,
        use_wake_word=not ptt,
        on_transcription=_on_transcription,
        on_response=_on_response,
    )

    print("Loading speech-to-text model...", flush=True)
    stt.load()
    print(f"STT ready: {stt.active_model_name} on {stt.active_device}.", flush=True)
    if ptt:
        print("Push-to-Talk mode: press Enter to speak a command, or type 'quit' + Enter to exit.")
    else:
        print(
            "Say 'Hey Infinity' (or 'Infinity') followed by a command. Press Ctrl+C to exit.",
            flush=True,
        )

    manager.start()
    try:
        if ptt:
            while manager.state != VoiceState.STOPPED:
                try:
                    line = input()
                except EOFError:
                    break
                if line.strip().lower() in {"quit", "exit"}:
                    break
                if manager.trigger_listen():
                    print("[listening...] Speak now.", flush=True)
                else:
                    print(f"[busy] Current state: {manager.state.value}", flush=True)
        else:
            while manager.state != VoiceState.STOPPED:
                time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nStopping voice assistant...")
    finally:
        manager.stop()
    return 0


def _cmd_mic_test(
    settings: Settings,
    *,
    device: str | None = None,
    seconds: float = 3.0,
) -> int:  # pragma: no cover
    parsed_device = _parse_device_arg(device)
    target_device = parsed_device if parsed_device is not None else settings.voice.input_device
    duration_s = max(1.0, min(seconds, 15.0))
    target_frames = round((duration_s * 1000.0) / 80.0)

    model_manager = ModelManager(settings.resolved_model_dir)
    vad = SileroVad(model_manager.vad_path())
    app_names = load_app_registry(settings.resolved_apps_file).names()
    stt = SpeechToText(
        settings.voice,
        settings.resolved_model_dir,
        initial_prompt=build_initial_prompt(app_names),
    )

    print("Loading speech-to-text model...", flush=True)
    stt.load()
    print(
        f"Recording {duration_s:.1f}s from device={target_device!r}... Speak a command now!",
        flush=True,
    )

    mic = MicrophoneStream(device=target_device)
    frames: list[np.ndarray] = []
    vad_probs: list[float] = []
    mic.start()
    try:
        for _ in range(target_frames):
            frame = mic.read(timeout=1.0)
            if frame is not None:
                frames.append(frame)
                vad_probs.append(vad.probability(frame))
    finally:
        mic.stop()

    if not frames:
        print("ERROR: No audio frames were captured from the microphone.", file=sys.stderr)
        return 3

    audio = np.concatenate(frames).astype(np.int16, copy=False)
    stats = measure_audio_levels(audio)
    max_vad = max(vad_probs) if vad_probs else 0.0
    speech_frames = sum(1 for p in vad_probs if p >= settings.voice.vad_threshold)

    print(f"Capture rate : {mic.capture_rate} Hz -> 16000 Hz ({len(frames)} frames)")
    print(
        f"Audio level  : RMS={stats.rms:.4f} ({stats.rms_dbfs:.1f} dBFS), "
        f"Peak={stats.peak:.4f} ({stats.peak_dbfs:.1f} dBFS)"
    )
    if stats.peak < 0.01:
        print("Warning      : Audio is nearly silent. Check Windows mic volume or try --device.")
    print(
        f"Silero VAD   : max_prob={max_vad:.2f}, "
        f"speech_frames={speech_frames}/{len(vad_probs)} (threshold={settings.voice.vad_threshold})"
    )

    transcription = stt.transcribe(audio)
    verdict = "low confidence" if transcription.is_low_confidence else "accepted"
    print(
        f"STT ({stt.active_model_name} on {stt.active_device}): "
        f"{transcription.text!r} "
        f"(logprob={transcription.avg_logprob:.2f}, "
        f"no_speech={transcription.no_speech_prob:.2f}, {verdict})"
    )
    return 0


def _read_api_token(*, token_stdin: bool) -> str:
    if token_stdin:
        token = sys.stdin.readline().strip()
        if not token:
            raise ValueError("Expected non-empty bearer token on stdin.")
        return token
    token = os.environ.get("INFINITY_API_TOKEN", "").strip()
    if not token:
        raise ValueError("API bearer token required via --token-stdin or INFINITY_API_TOKEN.")
    return token


def _cmd_serve(
    settings: Settings,
    *,
    host: str,
    port: int,
    token_stdin: bool,
) -> int:  # pragma: no cover
    token = _read_api_token(token_stdin=token_stdin)
    return run_server(settings, token, host=host, port=port)


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a POSIX-style exit code."""
    check_argv = argv if argv is not None else sys.argv[1:]
    if len(check_argv) == 1 and check_argv[0] == "native-host":
        from infinity.monitoring.native_host import run_native_host_loop

        return run_native_host_loop()

    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    try:
        settings = load_settings()
    except ValidationError as exc:
        print(_format_validation_error(exc), file=sys.stderr)
        return 2

    if args.command == "serve" and bool(args.no_console_log):
        settings = settings.model_copy(update={"log_to_console": False})

    ensure_directories(settings)
    logger = configure_logging(settings)
    logger.debug("Running CLI command '%s'.", args.command)

    try:
        if args.command == "info":
            return _cmd_info(settings)
        if args.command == "devices":
            return _cmd_devices()
        if args.command == "models":
            return _cmd_models(settings, args.models_action or "status")
        if args.command == "text":
            return _cmd_text(settings, speak=bool(args.speak))
        if args.command == "voice":
            return _cmd_voice(
                settings,
                device=args.device,
                verbose=bool(args.verbose),
                ptt=bool(args.ptt),
            )
        if args.command == "mic-test":
            return _cmd_mic_test(
                settings,
                device=args.device,
                seconds=float(args.seconds),
            )
        if args.command == "serve":
            return _cmd_serve(
                settings,
                host=str(args.host),
                port=int(args.port),
                token_stdin=bool(args.token_stdin),
            )
        if args.command == "native-host":
            from infinity.monitoring.native_host import run_native_host_loop

            return run_native_host_loop()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except AppRegistryError as exc:
        print(f"App registry error: {exc}", file=sys.stderr)
        return 2
    except (ModelNotFoundError, MicrophoneError) as exc:
        print(f"Voice error: {exc}", file=sys.stderr)
        return 3

    parser.print_help()
    return 0


def run() -> None:  # pragma: no cover
    """Console script entrypoint."""
    sys.exit(main())


if __name__ == "__main__":  # pragma: no cover
    run()
