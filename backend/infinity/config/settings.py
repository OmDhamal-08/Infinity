"""Typed application settings loaded from init kwargs, env, .env, TOML, and defaults."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

from infinity.config.paths import app_config_dir, app_data_dir, resolve_config_file


class VoiceSettings(BaseModel):
    """Configuration for the local voice pipeline."""

    input_device: int | str | None = None
    wake_word_engine: Literal["stt", "openwakeword"] = "stt"
    wake_word_model: str = "hey_infinity"
    wake_phrases: tuple[str, ...] = (
        "hey infinity",
        "ok infinity",
        "okay infinity",
        "hi infinity",
        "a infinity",
        "ay infinity",
        "eh infinity",
        "oh infinity",
        "infinity",
    )
    wake_word_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    wake_word_refractory_s: float = Field(default=2.0, ge=0.0, le=30.0)
    wake_preroll_ms: int = Field(default=480, ge=0, le=2000)
    wake_chime_enabled: bool = True
    vad_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    speech_start_ms: int = Field(default=160, ge=80, le=2000)
    silence_end_ms: int = Field(default=750, ge=160, le=5000)
    no_speech_timeout_s: float = Field(default=5.0, ge=1.0, le=30.0)
    max_utterance_s: float = Field(default=15.0, ge=2.0, le=60.0)
    stt_model: str = "auto"
    stt_device: Literal["auto", "cpu", "cuda"] = "auto"
    stt_compute_type: str = "auto"
    stt_language: str = "en"
    stt_beam_size: int = Field(default=5, ge=1, le=10)
    stt_initial_prompt: str | None = None
    stt_min_avg_logprob: float = Field(default=-1.2, ge=-5.0, le=0.0)
    stt_max_no_speech_prob: float = Field(default=0.75, ge=0.0, le=1.0)
    audio_normalize: bool = True
    tts_engine: Literal["piper", "sapi"] = "piper"
    piper_voice: str = "en_GB-alan-medium"


class DesktopSettings(BaseModel):
    """Preferences for the Tauri desktop application shell and UI."""

    theme: Literal["dark", "light", "system"] = "dark"
    auto_start_voice: bool = False
    minimize_to_tray: bool = True
    notifications_enabled: bool = True


class SyncSettings(BaseModel):
    """Optional cloud synchronization settings for Supabase."""

    enabled: bool = False
    supabase_url: str = ""
    supabase_anon_key: str = ""
    auto_sync_interval_s: int = Field(default=300, ge=30, le=3600)


class AISettings(BaseModel):
    """Optional Gemini AI routing and confirmation preferences."""

    enabled: bool = False
    model: str = "gemini-3.6-flash"
    confirmation_mode: Literal["destructive", "all"] = "destructive"
    max_plan_steps: int = Field(default=6, ge=1, le=12)
    timeout_s: float = Field(default=45.0, ge=5.0, le=120.0)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    privacy_notice_acknowledged: bool = False


class MonitoringSettings(BaseModel):
    """Consent-first local activity monitoring preferences."""

    consent_granted: bool = False
    enabled: bool = True
    track_window_titles: bool = False
    idle_threshold_s: int = Field(default=300, ge=30, le=3600)
    min_session_s: int = Field(default=2, ge=0, le=30)
    browser_extension_enabled: bool = True
    browser_extension_id: str = ""
    retention_days: int = Field(default=90, ge=7, le=3650)


class Settings(BaseSettings):
    """Runtime settings for the Infinity backend."""

    model_config = SettingsConfigDict(
        env_prefix="INFINITY_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_to_console: bool = True
    data_dir: Path | None = None
    log_dir: Path | None = None
    model_dir: Path | None = None
    db_file: Path | None = None
    apps_file: Path | None = None
    automation_file: Path | None = None
    workflows_file: Path | None = None
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    desktop: DesktopSettings = Field(default_factory=DesktopSettings)
    sync: SyncSettings = Field(default_factory=SyncSettings)
    ai: AISettings = Field(default_factory=AISettings)
    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir if self.data_dir is not None else app_data_dir()

    @property
    def resolved_log_dir(self) -> Path:
        return self.log_dir if self.log_dir is not None else self.resolved_data_dir / "logs"

    @property
    def resolved_model_dir(self) -> Path:
        return self.model_dir if self.model_dir is not None else self.resolved_data_dir / "models"

    @property
    def resolved_db_file(self) -> Path:
        return self.db_file if self.db_file is not None else self.resolved_data_dir / "infinity.db"

    @property
    def resolved_apps_file(self) -> Path:
        return self.apps_file if self.apps_file is not None else app_config_dir() / "apps.toml"

    @property
    def resolved_automation_file(self) -> Path:
        return (
            self.automation_file
            if self.automation_file is not None
            else app_config_dir() / "automation.toml"
        )

    @property
    def resolved_workflows_file(self) -> Path:
        return (
            self.workflows_file
            if self.workflows_file is not None
            else app_config_dir() / "workflows.toml"
        )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        del file_secret_settings
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            TomlConfigSettingsSource(settings_cls, toml_file=resolve_config_file()),
        )


def load_settings(**overrides: Any) -> Settings:
    """Instantiate and validate Settings with optional explicit keyword overrides."""
    return Settings(**overrides)


def ensure_directories(settings: Settings) -> None:
    """Create local data, log, and model directories if they do not exist."""
    for directory in (
        settings.resolved_data_dir,
        settings.resolved_log_dir,
        settings.resolved_model_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
