"""Centralized environment-driven configuration for LinguaBridge AI."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "LinguaBridge AI"
    app_version: str = "0.1.0"
    app_env: Literal["development", "production", "test"] = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8765
    log_level: str = "INFO"
    log_format: Literal["console", "json"] = "console"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,app://linguabridge"
    )

    # Security
    secret_encryption_key: str = ""
    local_api_auth_token: str = ""
    rate_limit_requests_per_minute: int = Field(default=180, ge=20, le=5000)

    # Google Gemini (server-side only!)
    gemini_api_key: str = ""
    gemini_api_version: str = "v1beta"
    gemini_live_model: str = "gemini-4-live"
    gemini_translate_live_model: str = "gemini-4-live-translate"
    gemini_text_model: str = "gemini-2.5-flash"
    gemini_transcribe_model: str = "gemini-transcribe-live-1"
    gemini_default_voice: str = "Kore"
    gemini_session_max_retries: int = 5
    gemini_reconnect_base_delay_sec: float = 1.0
    gemini_reconnect_max_delay_sec: float = 30.0
    gemini_context_trigger_tokens: int = 100_000
    gemini_context_target_tokens: int = 80_000

    # Database & Redis
    database_url: str = "sqlite+aiosqlite:///./data/linguabridge.db"
    redis_url: str = ""

    # Audio Engine
    audio_input_sample_rate: int = 16000
    audio_output_sample_rate: int = 24000
    audio_chunk_ms: int = 40
    audio_enable_noise_suppression: bool = True
    audio_enable_agc: bool = True
    audio_enable_echo_guard: bool = True
    audio_allow_system_mock_fallback: bool = True

    # Privacy defaults — storage & recording MUST be disabled by default
    privacy_store_transcripts_default: bool = False
    privacy_record_audio_default: bool = False
    privacy_log_raw_audio: bool = False
    privacy_require_consent: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def ensure_data_dir(self) -> None:
        if self.is_sqlite and ":///" in self.database_url:
            raw_path = self.database_url.split(":///", 1)[1]
            if raw_path and raw_path != ":memory:":
                Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
