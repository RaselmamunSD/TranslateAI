"""ORM models for the AI Interview Assistant module."""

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


class CandidateProfile(Base):
    """Single-user editable professional profile used to ground interview answers."""

    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    full_name: Mapped[str] = mapped_column(String(160), default="")
    professional_title: Mapped[str] = mapped_column(String(200), default="")
    years_experience: Mapped[float] = mapped_column(Float, default=0.0)
    technical_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    employment_history_json: Mapped[str] = mapped_column(Text, default="[]")
    previous_projects_json: Mapped[str] = mapped_column(Text, default="[]")
    certifications_json: Mapped[str] = mapped_column(Text, default="[]")
    github_url: Mapped[str] = mapped_column(String(300), default="")
    portfolio_url: Mapped[str] = mapped_column(String(300), default="")
    linkedin_info: Mapped[str] = mapped_column(Text, default="")
    career_objectives: Mapped[str] = mapped_column(Text, default="")
    strengths: Mapped[str] = mapped_column(Text, default="")
    weaknesses: Mapped[str] = mapped_column(Text, default="")
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    preferred_answer_length: Mapped[str] = mapped_column(String(16), default="short")
    custom_instructions: Mapped[str] = mapped_column(Text, default="")
    resume_filename: Mapped[str] = mapped_column(String(260), default="")
    raw_resume_text: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class InterviewSession(Base):
    """Live Interview Assistant or Mock Interview practice session."""

    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(200), default="Interview Session")
    interview_type: Mapped[str] = mapped_column(String(64), default="technical")
    target_role: Mapped[str] = mapped_column(String(160), default="")
    job_description: Mapped[str] = mapped_column(Text, default="")
    display_mode: Mapped[str] = mapped_column(String(32), default="learning")
    answer_length: Mapped[str] = mapped_column(String(16), default="short")
    tone: Mapped[str] = mapped_column(String(32), default="professional")
    context_window_size: Mapped[int] = mapped_column(Integer, default=8)
    is_mock_interview: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_answers_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    user_consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    store_transcripts: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="active")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    summary_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    turns: Mapped[list[InterviewTurn]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewTurn.turn_index",
    )


class InterviewTurn(Base):
    """Single detected question + generated answer (or mock interview Q&A evaluation)."""

    __tablename__ = "interview_turns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    turn_index: Mapped[int] = mapped_column(Integer, default=0)
    question_text: Mapped[str] = mapped_column(Text, default="")
    question_bengali: Mapped[str] = mapped_column(Text, default="")
    answer_english: Mapped[str] = mapped_column(Text, default="")
    answer_bengali: Mapped[str] = mapped_column(Text, default="")
    technical_explanation: Mapped[str] = mapped_column(Text, default="")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    follow_ups_json: Mapped[str] = mapped_column(Text, default="[]")
    star_breakdown_json: Mapped[str] = mapped_column(Text, default="{}")
    consistency_warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    candidate_answer: Mapped[str] = mapped_column(Text, default="")
    feedback_json: Mapped[str] = mapped_column(Text, default="{}")
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    is_follow_up: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    session: Mapped[InterviewSession] = relationship(back_populates="turns")
