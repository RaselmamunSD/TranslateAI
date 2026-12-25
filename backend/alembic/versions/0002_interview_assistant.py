"""Add AI Interview Assistant tables (candidate_profiles, interview_sessions, interview_turns)."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_interview_assistant"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(160), nullable=False, server_default=""),
        sa.Column("professional_title", sa.String(200), nullable=False, server_default=""),
        sa.Column("years_experience", sa.Float(), nullable=False, server_default="0"),
        sa.Column("technical_skills_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("employment_history_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("previous_projects_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("certifications_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("github_url", sa.String(300), nullable=False, server_default=""),
        sa.Column("portfolio_url", sa.String(300), nullable=False, server_default=""),
        sa.Column("linkedin_info", sa.Text(), nullable=False, server_default=""),
        sa.Column("career_objectives", sa.Text(), nullable=False, server_default=""),
        sa.Column("strengths", sa.Text(), nullable=False, server_default=""),
        sa.Column("weaknesses", sa.Text(), nullable=False, server_default=""),
        sa.Column("preferred_language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("preferred_answer_length", sa.String(16), nullable=False, server_default="short"),
        sa.Column("custom_instructions", sa.Text(), nullable=False, server_default=""),
        sa.Column("resume_filename", sa.String(260), nullable=False, server_default=""),
        sa.Column("raw_resume_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("interview_type", sa.String(64), nullable=False),
        sa.Column("target_role", sa.String(160), nullable=False, server_default=""),
        sa.Column("job_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("display_mode", sa.String(32), nullable=False, server_default="learning"),
        sa.Column("answer_length", sa.String(16), nullable=False, server_default="short"),
        sa.Column("tone", sa.String(32), nullable=False, server_default="professional"),
        sa.Column("context_window_size", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("is_mock_interview", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("ai_answers_enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("user_consent_granted", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("store_transcripts", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("feedback_json", sa.Text(), nullable=True),
    )

    op.create_table(
        "interview_turns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("turn_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("question_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("question_bengali", sa.Text(), nullable=False, server_default=""),
        sa.Column("answer_english", sa.Text(), nullable=False, server_default=""),
        sa.Column("answer_bengali", sa.Text(), nullable=False, server_default=""),
        sa.Column("technical_explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("keywords_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("follow_ups_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("star_breakdown_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("consistency_warnings_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("candidate_answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("feedback_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_follow_up", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_interview_turns_session_id", "interview_turns", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_interview_turns_session_id", table_name="interview_turns")
    op.drop_table("interview_turns")
    op.drop_table("interview_sessions")
    op.drop_table("candidate_profiles")
