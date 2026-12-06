"""Model download, verification, and local path management under %LOCALAPPDATA%\\Infinity."""

from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

logger = logging.getLogger("infinity.voice.model_manager")

_PIPER_VOICES_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"


class ModelNotFoundError(FileNotFoundError):
    """Raised when a required local voice model file is missing."""


def piper_voice_urls(voice_name: str) -> tuple[str, str]:
    """Derive Hugging Face (.onnx, .onnx.json) URLs from a Piper voice name.

    Example: 'en_GB-alan-medium' ->
      .../en/en_GB/alan/medium/en_GB-alan-medium.onnx
    """
    parts = voice_name.strip().split("-")
    if len(parts) < 3 or "_" not in parts[0]:
        raise ValueError(
            f"Invalid Piper voice name '{voice_name}'. "
            "Expected format '<lang>_<REGION>-<name>-<quality>'."
        )
    locale = parts[0]
    lang = locale.split("_", 1)[0]
    quality = parts[-1]
    speaker = "-".join(parts[1:-1])
    base = f"{_PIPER_VOICES_BASE}/{lang}/{locale}/{speaker}/{quality}/{voice_name}"
    return f"{base}.onnx", f"{base}.onnx.json"


def _download_atomic(url: str, dest: Path) -> None:  # pragma: no cover
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, tmp_path)
        tmp_path.replace(dest)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _whisper_cache_dir_names(model_name: str) -> set[str]:
    """Return candidate Hugging Face cache folder tokens for a faster-whisper model name."""
    candidates: set[str] = {f"faster-whisper-{model_name}"}
    if "/" in model_name:
        candidates.add(f"models--{model_name.replace('/', '--')}")
    try:
        from faster_whisper.utils import _MODELS

        repo_id = _MODELS.get(model_name)
        if repo_id:
            candidates.add(f"models--{repo_id.replace('/', '--')}")
    except Exception:
        pass
    return candidates


class ModelManager:
    """Manages local openWakeWord, Silero VAD, Whisper, and Piper model files."""

    def __init__(self, model_dir: Path) -> None:
        self._root = model_dir

    @property
    def openwakeword_dir(self) -> Path:
        return self._root / "openwakeword"

    @property
    def whisper_dir(self) -> Path:
        return self._root / "whisper"

    @property
    def piper_dir(self) -> Path:
        return self._root / "piper"

    def _find_wake_word_file(self, name: str) -> Path | None:
        if not self.openwakeword_dir.is_dir():
            return None
        exact = self.openwakeword_dir / f"{name}.onnx"
        if exact.is_file():
            return exact
        matches = sorted(self.openwakeword_dir.glob(f"{name}*.onnx"))
        return matches[0] if matches else None

    def wake_word_path(self, name: str = "hey_infinity") -> Path:
        found = self._find_wake_word_file(name)
        if found is None:
            raise ModelNotFoundError(
                f"Wake-word model '{name}' is missing in {self.openwakeword_dir}. "
                "Please run `infinity models download`."
            )
        return found

    def melspec_path(self) -> Path:
        path = self.openwakeword_dir / "melspectrogram.onnx"
        if not path.is_file():
            raise ModelNotFoundError(f"Missing {path}. Please run `infinity models download`.")
        return path

    def embedding_path(self) -> Path:
        path = self.openwakeword_dir / "embedding_model.onnx"
        if not path.is_file():
            raise ModelNotFoundError(f"Missing {path}. Please run `infinity models download`.")
        return path

    def vad_path(self) -> Path:
        path = self.openwakeword_dir / "silero_vad.onnx"
        if not path.is_file():
            raise ModelNotFoundError(
                f"Missing Silero VAD model {path}. Please run `infinity models download`."
            )
        return path

    def piper_voice_path(self, voice_name: str = "en_GB-alan-medium") -> Path:
        onnx_path = self.piper_dir / f"{voice_name}.onnx"
        json_path = self.piper_dir / f"{voice_name}.onnx.json"
        if not onnx_path.is_file() or not json_path.is_file():
            raise ModelNotFoundError(
                f"Piper voice '{voice_name}' is missing in {self.piper_dir}. "
                "Please run `infinity models download`."
            )
        return onnx_path

    def whisper_model_present(self, model_name: str) -> bool:
        if not self.whisper_dir.is_dir():
            return False
        candidates = _whisper_cache_dir_names(model_name)
        return any(
            (p.name in candidates or any(token in p.name for token in candidates))
            and any(p.rglob("model.bin"))
            for p in self.whisper_dir.iterdir()
            if p.is_dir()
        )

    def status(
        self,
        *,
        wake_word: str = "hey_infinity",
        wake_word_engine: str = "stt",
        whisper_model: str = "large-v3-turbo",
        piper_voice: str = "en_GB-alan-medium",
    ) -> dict[str, bool]:
        """Return availability status of all required local voice models."""
        statuses: dict[str, bool] = {}
        if wake_word_engine == "openwakeword":
            melspec_ok = (self.openwakeword_dir / "melspectrogram.onnx").is_file()
            statuses[f"wake_word:{wake_word}"] = self._find_wake_word_file(wake_word) is not None
            statuses["openwakeword:melspectrogram"] = melspec_ok
            statuses["openwakeword:embedding"] = (
                self.openwakeword_dir / "embedding_model.onnx"
            ).is_file()
        statuses["vad:silero_vad"] = (self.openwakeword_dir / "silero_vad.onnx").is_file()
        statuses[f"whisper:{whisper_model}"] = self.whisper_model_present(whisper_model)
        statuses[f"piper:{piper_voice}"] = (self.piper_dir / f"{piper_voice}.onnx").is_file() and (
            self.piper_dir / f"{piper_voice}.onnx.json"
        ).is_file()
        return statuses

    def ensure_vad(self) -> Path:  # pragma: no cover
        """Ensure the local Silero VAD ONNX model is present."""
        self.openwakeword_dir.mkdir(parents=True, exist_ok=True)
        target = self.openwakeword_dir / "silero_vad.onnx"
        if not target.is_file():
            import openwakeword

            url = str(openwakeword.VAD_MODELS["silero_vad"]["download_url"])
            logger.info("Downloading Silero VAD model...")
            _download_atomic(url, target)
        return self.vad_path()

    def ensure_wake_word(self, name: str = "hey_infinity") -> Path:  # pragma: no cover
        self.openwakeword_dir.mkdir(parents=True, exist_ok=True)
        self.ensure_vad()
        needs_features = (
            not (self.openwakeword_dir / "melspectrogram.onnx").is_file()
            or not (self.openwakeword_dir / "embedding_model.onnx").is_file()
        )
        if needs_features:
            import openwakeword

            for feature_model in openwakeword.FEATURE_MODELS.values():
                onnx_url = str(feature_model["download_url"]).replace(".tflite", ".onnx")
                dest = self.openwakeword_dir / onnx_url.rsplit("/", 1)[-1]
                if not dest.is_file():
                    logger.info("Downloading openWakeWord feature model '%s'...", dest.name)
                    _download_atomic(onnx_url, dest)
        if self._find_wake_word_file(name) is None:
            import openwakeword.utils

            logger.info("Downloading openWakeWord model (%s)...", name)
            openwakeword.utils.download_models(
                model_names=[name],
                target_directory=str(self.openwakeword_dir),
            )
        return self.wake_word_path(name)

    def ensure_whisper(self, model_name: str) -> Path:  # pragma: no cover
        import faster_whisper.utils

        self.whisper_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Ensuring faster-whisper model '%s'...", model_name)
        downloaded = faster_whisper.utils.download_model(
            model_name,
            cache_dir=str(self.whisper_dir),
        )
        return Path(downloaded)

    def ensure_piper_voice(self, voice_name: str = "en_GB-alan-medium") -> Path:  # pragma: no cover
        onnx_url, json_url = piper_voice_urls(voice_name)
        onnx_dest = self.piper_dir / f"{voice_name}.onnx"
        json_dest = self.piper_dir / f"{voice_name}.onnx.json"
        if not onnx_dest.is_file():
            logger.info("Downloading Piper voice '%s'...", voice_name)
            _download_atomic(onnx_url, onnx_dest)
        if not json_dest.is_file():
            _download_atomic(json_url, json_dest)
        return onnx_dest
