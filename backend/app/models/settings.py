"""Persisted application preferences & encrypted optional Gemini API key."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    # Encrypted server-side API key override (never sent to frontend)
    encrypted_gemini_api_key: Mapped[str] = mapped_column(Text, default="")

    # Model & Voice
    live_model: Mapped[str] = mapped_column(String(120), default="gemini-4-live")
    text_model: Mapped[str] = mapped_column(String(120), default="gemini-2.5-flash")
    outgoing_voice: Mapped[str] = mapped_column(String(64), default="Kore")
    incoming_voice: Mapped[str] = mapped_column(String(64), default="Zephyr")
    speech_speed: Mapped[float] = mapped_column(Float, default=1.0)
    voice_cloning_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # Disabled by default

    # Translation Defaults
    default_mode: Mapped[str] = mapped_column(String(48), default="bidirectional")
    communication_style: Mapped[str] = mapped_column(String(32), default="professional")
    auto_delivery_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    preview_sensitive_info: Mapped[bool] = mapped_column(Boolean, default=True)
    warn_uncertain_numbers: Mapped[bool] = mapped_column(Boolean, default=True)
    improve_grammar: Mapped[bool] = mapped_column(Boolean, default=True)
    mix_language_support: Mapped[bool] = mapped_column(Boolean, default=True)

    # Audio Device Selections
    physical_mic_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    virtual_mic_output_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    headphones_output_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    loopback_input_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    input_gain: Mapped[float] = mapped_column(Float, default=1.0)
    outgoing_gain: Mapped[float] = mapped_column(Float, default=1.0)
    incoming_gain: Mapped[float] = mapped_column(Float, default=1.0)
    noise_suppression_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    noise_suppression_strength: Mapped[float] = mapped_column(Float, default=0.6)
    agc_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    echo_guard_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_reconnect_devices: Mapped[bool] = mapped_column(Boolean, default=True)
    vad_mode: Mapped[str] = mapped_column(String(32), default="auto")  # auto | push_to_talk
    push_to_talk_key: Mapped[str] = mapped_column(String(32), default="Space")

    # Privacy — strictly opt-in!
    store_transcripts_by_default: Mapped[bool] = mapped_column(Boolean, default=False)
    record_audio_by_default: Mapped[bool] = mapped_column(Boolean, default=False)
    require_client_consent_reminder: Mapped[bool] = mapped_column(Boolean, default=True)
    retention_days: Mapped[int] = mapped_column(Integer, default=30)

    # UI Preferences
    ui_language: Mapped[str] = mapped_column(String(8), default="en")  # en | bn
    theme: Mapped[str] = mapped_column(String(16), default="dark")  # light | dark | system
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
