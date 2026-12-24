"""Shared API schemas and enums."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class TranslationMode(StrEnum):
    BIDIRECTIONAL = "bidirectional"
    BN_TO_EN = "bn_to_en"
    EN_TO_BN = "en_to_bn"
    TRANSCRIPT_ONLY = "transcript_only"
    TTS_ONLY = "tts_only"


class CommunicationStyle(StrEnum):
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    FORMAL = "formal"
    CASUAL = "casual"


class StatusMessage(BaseModel):
    ok: bool = True
    message: str
