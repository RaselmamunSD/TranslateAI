"""Meeting session and transcript Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .common import CommunicationStyle, TranslationMode


class MeetingStartRequest(BaseModel):
    title: str = Field(default="Client Meeting", min_length=1, max_length=200)
    platform: str = Field(default="zoom", max_length=64)
    mode: TranslationMode = TranslationMode.BIDIRECTIONAL
    tone: CommunicationStyle = CommunicationStyle.PROFESSIONAL
    user_consent_granted: bool = False
    client_consent_confirmed: bool = False
    store_transcripts: bool = False


class MeetingControlRequest(BaseModel):
    mode: TranslationMode | None = None
    tone: CommunicationStyle | None = None
    mute_outgoing_tts: bool | None = None
    mute_incoming_tts: bool | None = None
    push_to_talk_active: bool | None = None
    auto_delivery_enabled: bool | None = None


class TranscriptEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    direction: str
    speaker: str
    source_language: str
    target_language: str
    source_text: str
    translated_text: str
    corrected_text: str | None = None
    confidence: float
    latency_ms: float
    warning_flags: list[str] = Field(default_factory=list)
    is_final: bool
    created_at: datetime


class TranscriptCorrectionRequest(BaseModel):
    corrected_text: str = Field(min_length=1, max_length=4000)


class MeetingSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    platform: str
    mode: str
    tone: str
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int
    avg_latency_ms: float
    total_input_tokens: int
    total_output_tokens: int
    user_consent_granted: bool
    client_consent_confirmed: bool
    transcript_storage_enabled: bool
    summary_text: str | None = None
    action_items: list[str] = Field(default_factory=list)
    extracted_terms: list[str] = Field(default_factory=list)


class MeetingDetailOut(MeetingSessionOut):
    transcripts: list[TranscriptEntryOut] = Field(default_factory=list)


class LiveSessionStateOut(BaseModel):
    active: bool
    paused: bool
    meeting_id: str | None = None
    title: str | None = None
    platform: str = "zoom"
    mode: str = "bidirectional"
    tone: str = "professional"
    vad_mode: str = "auto"
    mute_outgoing_tts: bool = False
    mute_incoming_tts: bool = False
    push_to_talk_active: bool = False
    auto_delivery_enabled: bool = True
    duration_seconds: int = 0
    latency_ms: float = 0.0
    gemini_status: str = "idle"
    audio_status: str = "idle"
    pending_preview_text: str | None = None
    isolation_stats: dict[str, int] = Field(default_factory=dict)
