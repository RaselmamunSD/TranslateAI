"""Meeting, transcript, and summary ORM models."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _uuid() -> str:
    return str(uuid.uuid4())


class MeetingSession(Base):
    __tablename__ = "meeting_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), default="Untitled Meeting")
    platform: Mapped[str] = mapped_column(String(64), default="zoom")
    mode: Mapped[str] = mapped_column(String(48), default="bidirectional")
    tone: Mapped[str] = mapped_column(String(32), default="professional")
    status: Mapped[str] = mapped_column(String(32), default="active")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    total_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    user_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    client_consent_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    transcript_storage_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_items_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_terms_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    transcripts: Mapped[list[TranscriptEntry]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="TranscriptEntry.created_at",
    )


class TranscriptEntry(Base):
    __tablename__ = "transcript_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("meeting_sessions.id", ondelete="CASCADE"), index=True
    )
    direction: Mapped[str] = mapped_column(String(16))  # outgoing (bn->en) | incoming (en->bn)
    speaker: Mapped[str] = mapped_column(String(32), default="user")  # user | client
    source_language: Mapped[str] = mapped_column(String(16), default="bn-BD")
    target_language: Mapped[str] = mapped_column(String(16), default="en-US")
    source_text: Mapped[str] = mapped_column(Text)
    translated_text: Mapped[str] = mapped_column(Text)
    corrected_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    warning_flags_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_final: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )

    meeting: Mapped[MeetingSession] = relationship(back_populates="transcripts")
