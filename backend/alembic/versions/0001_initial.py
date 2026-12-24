"""Initial schema for LinguaBridge AI."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "meeting_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("platform", sa.String(64), nullable=False),
        sa.Column("mode", sa.String(48), nullable=False),
        sa.Column("tone", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("user_consent_granted", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("client_consent_confirmed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("transcript_storage_enabled", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("action_items_json", sa.Text(), nullable=True),
        sa.Column("extracted_terms_json", sa.Text(), nullable=True),
    )

    op.create_table(
        "transcript_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("meeting_id", sa.String(36), sa.ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("direction", sa.String(16), nullable=False),
        sa.Column("speaker", sa.String(32), nullable=False),
        sa.Column("source_language", sa.String(16), nullable=False),
        sa.Column("target_language", sa.String(16), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("corrected_text", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("warning_flags_json", sa.Text(), nullable=True),
        sa.Column("is_final", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_transcript_entries_meeting_id", "transcript_entries", ["meeting_id"])

    op.create_table(
        "glossary_terms",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("term", sa.String(120), unique=True, nullable=False),
        sa.Column("preferred_translation", sa.String(200), nullable=False, server_default=""),
        sa.Column("category", sa.String(64), nullable=False, server_default="technical"),
        sa.Column("pronunciation_hint", sa.String(160), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("preserve_exact", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("encrypted_gemini_api_key", sa.Text(), nullable=False, server_default=""),
        sa.Column("live_model", sa.String(120), nullable=False),
        sa.Column("text_model", sa.String(120), nullable=False),
        sa.Column("outgoing_voice", sa.String(64), nullable=False),
        sa.Column("incoming_voice", sa.String(64), nullable=False),
        sa.Column("speech_speed", sa.Float(), nullable=False, server_default="1"),
        sa.Column("voice_cloning_enabled", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("default_mode", sa.String(48), nullable=False),
        sa.Column("communication_style", sa.String(32), nullable=False),
        sa.Column("auto_delivery_enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("preview_sensitive_info", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("warn_uncertain_numbers", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("improve_grammar", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("mix_language_support", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("physical_mic_id", sa.String(160), nullable=True),
        sa.Column("virtual_mic_output_id", sa.String(160), nullable=True),
        sa.Column("headphones_output_id", sa.String(160), nullable=True),
        sa.Column("loopback_input_id", sa.String(160), nullable=True),
        sa.Column("input_gain", sa.Float(), nullable=False, server_default="1"),
        sa.Column("outgoing_gain", sa.Float(), nullable=False, server_default="1"),
        sa.Column("incoming_gain", sa.Float(), nullable=False, server_default="1"),
        sa.Column("noise_suppression_enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("noise_suppression_strength", sa.Float(), nullable=False, server_default="0.6"),
        sa.Column("agc_enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("echo_guard_enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("auto_reconnect_devices", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("vad_mode", sa.String(32), nullable=False, server_default="auto"),
        sa.Column("push_to_talk_key", sa.String(32), nullable=False, server_default="Space"),
        sa.Column("store_transcripts_by_default", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("record_audio_by_default", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("require_client_consent_reminder", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("retention_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("ui_language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("theme", sa.String(16), nullable=False, server_default="dark"),
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "usage_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("meeting_id", sa.String(36), nullable=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("operation", sa.String(48), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("audio_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "consent_audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(64), nullable=False),
        sa.Column("granted", sa.String(16), nullable=False),
        sa.Column("details", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("consent_audit_logs")
    op.drop_table("usage_records")
    op.drop_table("app_settings")
    op.drop_table("glossary_terms")
    op.drop_index("ix_transcript_entries_meeting_id", table_name="transcript_entries")
    op.drop_table("transcript_entries")
    op.drop_table("meeting_sessions")
