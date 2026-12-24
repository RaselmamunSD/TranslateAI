"""Gemini text translation, voice catalog, and connectivity schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .common import CommunicationStyle


class VoiceOptionOut(BaseModel):
    name: str
    style: str
    description: str
    recommended_for: str


class TextTranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    source_language: str = Field(default="bn-BD", max_length=16)
    target_language: str = Field(default="en-US", max_length=16)
    tone: CommunicationStyle = CommunicationStyle.PROFESSIONAL
    improve_grammar: bool = True
    deliver_tts: bool = False


class TextTranslateResponse(BaseModel):
    source_text: str
    translated_text: str
    source_language: str
    target_language: str
    model: str
    latency_ms: float
    warnings: list[str] = Field(default_factory=list)
    requires_preview: bool = False
    has_commitment_risk: bool = False
    uncertain_numbers: list[str] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class GeminiTestResponse(BaseModel):
    ok: bool
    configured: bool
    live_model: str
    text_model: str
    latency_ms: float
    message: str


class UsageSummaryOut(BaseModel):
    total_input_tokens: int
    total_output_tokens: int
    total_audio_seconds: float
    total_estimated_cost_usd: float
    session_count: int
    by_model: dict[str, dict[str, float | int]]
    recent_records: list[dict[str, object]]
