"""Settings and privacy schemas (never return plaintext API keys)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AppSettingsOut(BaseModel):
    gemini_key_configured: bool
    gemini_key_hint: str
    gemini_key_source: str  # env | stored | none
    live_model: str
    text_model: str
    outgoing_voice: str
    incoming_voice: str
    speech_speed: float
    voice_cloning_enabled: bool

    default_mode: str
    communication_style: str
    auto_delivery_enabled: bool
    preview_sensitive_info: bool
    warn_uncertain_numbers: bool
    improve_grammar: bool
    mix_language_support: bool

    physical_mic_id: str | None
    virtual_mic_output_id: str | None
    headphones_output_id: str | None
    loopback_input_id: str | None
    input_gain: float
    outgoing_gain: float
    incoming_gain: float
    noise_suppression_enabled: bool
    noise_suppression_strength: float
    agc_enabled: bool
    echo_guard_enabled: bool
    auto_reconnect_devices: bool
    vad_mode: str
    push_to_talk_key: str

    store_transcripts_by_default: bool
    record_audio_by_default: bool
    require_client_consent_reminder: bool
    retention_days: int

    ui_language: str
    theme: str
    onboarding_completed: bool
    updated_at: datetime


class AppSettingsUpdate(BaseModel):
    live_model: str | None = Field(default=None, max_length=120)
    text_model: str | None = Field(default=None, max_length=120)
    outgoing_voice: str | None = Field(default=None, max_length=64)
    incoming_voice: str | None = Field(default=None, max_length=64)
    speech_speed: float | None = Field(default=None, ge=0.75, le=1.5)
    voice_cloning_enabled: bool | None = None

    default_mode: str | None = Field(default=None, max_length=48)
    communication_style: str | None = Field(default=None, max_length=32)
    auto_delivery_enabled: bool | None = None
    preview_sensitive_info: bool | None = None
    warn_uncertain_numbers: bool | None = None
    improve_grammar: bool | None = None
    mix_language_support: bool | None = None

    physical_mic_id: str | None = None
    virtual_mic_output_id: str | None = None
    headphones_output_id: str | None = None
    loopback_input_id: str | None = None
    input_gain: float | None = Field(default=None, ge=0.0, le=3.0)
    outgoing_gain: float | None = Field(default=None, ge=0.0, le=2.5)
    incoming_gain: float | None = Field(default=None, ge=0.0, le=2.5)
    noise_suppression_enabled: bool | None = None
    noise_suppression_strength: float | None = Field(default=None, ge=0.0, le=1.0)
    agc_enabled: bool | None = None
    echo_guard_enabled: bool | None = None
    auto_reconnect_devices: bool | None = None
    vad_mode: str | None = Field(default=None, pattern="^(auto|push_to_talk)$")
    push_to_talk_key: str | None = Field(default=None, max_length=32)

    store_transcripts_by_default: bool | None = None
    record_audio_by_default: bool | None = None
    require_client_consent_reminder: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=365)

    ui_language: str | None = Field(default=None, pattern="^(en|bn)$")
    theme: str | None = Field(default=None, pattern="^(light|dark|system)$")
    onboarding_completed: bool | None = None


class GeminiKeyUpdateRequest(BaseModel):
    api_key: str = Field(min_length=10, max_length=256)


class ConsentLogRequest(BaseModel):
    event_type: str = Field(max_length=64)
    scope: str = Field(max_length=64)
    granted: bool
    details: str = Field(default="", max_length=500)
