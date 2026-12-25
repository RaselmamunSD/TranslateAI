"""Pydantic schemas for the AI Interview Assistant module."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from .common import CommunicationStyle


class InterviewType(StrEnum):
    HR = "hr"
    BEHAVIORAL = "behavioral"
    TECHNICAL = "technical"
    DEVOPS = "devops"
    BACKEND = "backend"
    PYTHON = "python"
    DJANGO = "django"
    FASTAPI = "fastapi"
    AWS = "aws"
    SYSTEM_DESIGN = "system_design"
    FREELANCE_DISCOVERY = "freelance_discovery"
    PROJECT_DISCUSSION = "project_discussion"
    SALARY_NEGOTIATION = "salary_negotiation"
    CUSTOM = "custom"


class AnswerLength(StrEnum):
    SHORT = "short"  # 1-2 sentences
    MEDIUM = "medium"  # 3-5 sentences
    DETAILED = "detailed"  # 6-10 sentences


class AnswerDisplayMode(StrEnum):
    QUICK = "quick"
    LEARNING = "learning"
    TECHNICAL = "technical"
    STAR = "star"


class AnswerTransformAction(StrEnum):
    REGENERATE = "regenerate"
    SHORTEN = "shorten"
    EXPAND = "expand"
    SIMPLIFY = "simplify"
    EXPLAIN_BN = "explain_bn"


class EmploymentItem(BaseModel):
    company: str = ""
    role: str = ""
    duration: str = ""
    highlights: str = ""


class ProjectItem(BaseModel):
    name: str = ""
    stack: str = ""
    description: str = ""
    role: str = ""


class CandidateProfileIn(BaseModel):
    full_name: str = Field(default="", max_length=160)
    professional_title: str = Field(default="", max_length=200)
    years_experience: float = Field(default=0.0, ge=0.0, le=60.0)
    technical_skills: list[str] = Field(default_factory=list)
    employment_history: list[EmploymentItem] = Field(default_factory=list)
    previous_projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    github_url: str = Field(default="", max_length=300)
    portfolio_url: str = Field(default="", max_length=300)
    linkedin_info: str = Field(default="", max_length=4000)
    career_objectives: str = Field(default="", max_length=2000)
    strengths: str = Field(default="", max_length=2000)
    weaknesses: str = Field(default="", max_length=2000)
    preferred_language: str = Field(default="en", pattern="^(en|bn)$")
    preferred_answer_length: AnswerLength = AnswerLength.SHORT
    custom_instructions: str = Field(default="", max_length=2000)
    resume_filename: str = Field(default="", max_length=260)
    raw_resume_text: str = Field(default="", max_length=25000)


class CandidateProfileOut(CandidateProfileIn):
    updated_at: datetime


class ResumeParseDraftOut(BaseModel):
    filename: str
    extracted_text: str
    suggested_profile: CandidateProfileIn
    parser_method: str  # gemini | heuristic
    warnings: list[str] = Field(default_factory=list)


class InterviewSessionStartRequest(BaseModel):
    title: str = Field(default="Interview Session", min_length=1, max_length=200)
    interview_type: InterviewType = InterviewType.TECHNICAL
    target_role: str = Field(default="", max_length=160)
    job_description: str = Field(default="", max_length=8000)
    display_mode: AnswerDisplayMode = AnswerDisplayMode.LEARNING
    answer_length: AnswerLength = AnswerLength.SHORT
    tone: CommunicationStyle = CommunicationStyle.PROFESSIONAL
    context_window_size: int = Field(default=8, ge=1, le=30)
    is_mock_interview: bool = False
    ai_answers_enabled: bool = True
    user_consent_granted: bool = False
    store_transcripts: bool = False


class InterviewControlsRequest(BaseModel):
    display_mode: AnswerDisplayMode | None = None
    answer_length: AnswerLength | None = None
    tone: CommunicationStyle | None = None
    detection_paused: bool | None = None
    ai_answers_enabled: bool | None = None
    context_window_size: int | None = Field(default=None, ge=1, le=30)


class ManualQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AnswerTransformRequest(BaseModel):
    action: AnswerTransformAction
    question: str = Field(min_length=2, max_length=2000)
    current_answer: str = Field(default="", max_length=6000)
    tone: CommunicationStyle | None = None


class InterviewTurnOut(BaseModel):
    id: str
    session_id: str
    turn_index: int
    question_text: str
    question_bengali: str
    answer_english: str
    answer_bengali: str
    technical_explanation: str
    keywords: list[str] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    star_breakdown: dict[str, str] = Field(default_factory=dict)
    consistency_warnings: list[str] = Field(default_factory=list)
    candidate_answer: str = ""
    feedback: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0
    is_follow_up: bool = False
    created_at: datetime


class InterviewSessionOut(BaseModel):
    id: str
    title: str
    interview_type: str
    target_role: str
    job_description: str
    display_mode: str
    answer_length: str
    tone: str
    context_window_size: int
    is_mock_interview: bool
    ai_answers_enabled: bool
    user_consent_granted: bool
    store_transcripts: bool
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int
    summary_text: str | None = None
    feedback: dict[str, Any] = Field(default_factory=dict)


class InterviewSessionDetailOut(InterviewSessionOut):
    turns: list[InterviewTurnOut] = Field(default_factory=list)


class InterviewLiveStateOut(BaseModel):
    active: bool = False
    detection_paused: bool = False
    generating: bool = False
    session_id: str | None = None
    title: str | None = None
    interview_type: str = "technical"
    target_role: str = ""
    display_mode: str = "learning"
    answer_length: str = "short"
    tone: str = "professional"
    context_window_size: int = 8
    is_mock_interview: bool = False
    ai_answers_enabled: bool = True
    audio_status: str = "idle"
    transcription_status: str = "idle"
    duration_seconds: int = 0
    latency_ms: float = 0.0
    live_transcript: str = ""
    current_turn: dict[str, Any] | None = None
    turns_count: int = 0


class MockQuestionRequest(BaseModel):
    interview_type: InterviewType = InterviewType.TECHNICAL
    target_role: str = Field(default="Backend Developer", max_length=160)
    job_description: str = Field(default="", max_length=6000)
    previous_questions: list[str] = Field(default_factory=list)
    difficulty: str = Field(default="intermediate", pattern="^(junior|intermediate|senior)$")


class MockEvaluateRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    candidate_answer: str = Field(min_length=2, max_length=6000)
    interview_type: InterviewType = InterviewType.TECHNICAL
    target_role: str = Field(default="Backend Developer", max_length=160)


class MockSummaryRequest(BaseModel):
    interview_type: InterviewType = InterviewType.TECHNICAL
    target_role: str = Field(default="Backend Developer", max_length=160)
    qa_pairs: list[dict[str, str]] = Field(default_factory=list)
