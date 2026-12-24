"""Meeting session persistence and history service."""

from __future__ import annotations

import contextlib
import json
from datetime import UTC, datetime

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import MeetingSession, TranscriptEntry, UsageRecord
from app.schemas import MeetingDetailOut, MeetingSessionOut
from app.services.transcripts.service import entry_to_out


def meeting_to_out(meeting: MeetingSession) -> MeetingSessionOut:
    actions: list[str] = []
    terms: list[str] = []
    if meeting.action_items_json:
        with contextlib.suppress(json.JSONDecodeError):
            actions = [str(x) for x in json.loads(meeting.action_items_json)]
    if meeting.extracted_terms_json:
        with contextlib.suppress(json.JSONDecodeError):
            terms = [str(x) for x in json.loads(meeting.extracted_terms_json)]
    return MeetingSessionOut(
        id=meeting.id,
        title=meeting.title,
        platform=meeting.platform,
        mode=meeting.mode,
        tone=meeting.tone,
        status=meeting.status,
        started_at=meeting.started_at,
        ended_at=meeting.ended_at,
        duration_seconds=meeting.duration_seconds,
        avg_latency_ms=round(meeting.avg_latency_ms, 1),
        total_input_tokens=meeting.total_input_tokens,
        total_output_tokens=meeting.total_output_tokens,
        user_consent_granted=meeting.user_consent_granted,
        client_consent_confirmed=meeting.client_consent_confirmed,
        transcript_storage_enabled=meeting.transcript_storage_enabled,
        summary_text=meeting.summary_text,
        action_items=actions,
        extracted_terms=terms,
    )


class MeetingSessionService:
    """CRUD for meeting history records and usage attribution."""

    async def create(
        self,
        db: AsyncSession,
        *,
        title: str,
        platform: str,
        mode: str,
        tone: str,
        user_consent_granted: bool,
        client_consent_confirmed: bool,
        transcript_storage_enabled: bool,
    ) -> MeetingSession:
        meeting = MeetingSession(
            title=title,
            platform=platform,
            mode=mode,
            tone=tone,
            status="active",
            user_consent_granted=user_consent_granted,
            client_consent_confirmed=client_consent_confirmed,
            transcript_storage_enabled=transcript_storage_enabled,
        )
        db.add(meeting)
        await db.commit()
        await db.refresh(meeting)
        return meeting

    async def finish(
        self,
        db: AsyncSession,
        meeting_id: str,
        *,
        duration_seconds: int,
        avg_latency_ms: float,
        input_tokens: int,
        output_tokens: int,
    ) -> MeetingSession | None:
        meeting = await db.get(MeetingSession, meeting_id)
        if not meeting:
            return None
        meeting.status = "completed"
        meeting.ended_at = datetime.now(UTC)
        meeting.duration_seconds = duration_seconds
        meeting.avg_latency_ms = avg_latency_ms
        meeting.total_input_tokens = input_tokens
        meeting.total_output_tokens = output_tokens
        await db.commit()
        await db.refresh(meeting)
        return meeting

    async def list_meetings(
        self,
        db: AsyncSession,
        *,
        search: str | None = None,
        platform: str | None = None,
        limit: int = 50,
    ) -> list[MeetingSession]:
        stmt = select(MeetingSession)
        if platform and platform != "all":
            stmt = stmt.where(MeetingSession.platform == platform)
        if search and search.strip():
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(MeetingSession.title.ilike(like), MeetingSession.summary_text.ilike(like))
            )
        stmt = stmt.order_by(MeetingSession.started_at.desc()).limit(limit)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_detail(self, db: AsyncSession, meeting_id: str) -> MeetingDetailOut:
        meeting = await db.get(MeetingSession, meeting_id)
        if not meeting:
            raise NotFoundError("Meeting session not found")
        stmt = (
            select(TranscriptEntry)
            .where(TranscriptEntry.meeting_id == meeting_id)
            .order_by(TranscriptEntry.created_at.asc())
        )
        entries = list((await db.execute(stmt)).scalars().all())
        base = meeting_to_out(meeting)
        return MeetingDetailOut(**base.model_dump(), transcripts=[entry_to_out(e) for e in entries])

    async def delete_meeting(self, db: AsyncSession, meeting_id: str) -> None:
        meeting = await db.get(MeetingSession, meeting_id)
        if not meeting:
            raise NotFoundError("Meeting session not found")
        await db.delete(meeting)
        await db.commit()

    async def delete_all(self, db: AsyncSession) -> None:
        await db.execute(delete(TranscriptEntry))
        await db.execute(delete(MeetingSession))
        await db.commit()

    async def save_summary(
        self,
        db: AsyncSession,
        meeting_id: str,
        *,
        summary: str,
        action_items: list[str],
        extracted_terms: list[str],
    ) -> MeetingSession:
        meeting = await db.get(MeetingSession, meeting_id)
        if not meeting:
            raise NotFoundError("Meeting session not found")
        meeting.summary_text = summary
        meeting.action_items_json = json.dumps(action_items)
        meeting.extracted_terms_json = json.dumps(extracted_terms)
        await db.commit()
        await db.refresh(meeting)
        return meeting

    async def record_usage(
        self,
        db: AsyncSession,
        *,
        meeting_id: str | None,
        model: str,
        operation: str,
        input_tokens: int,
        output_tokens: int,
        audio_seconds: float = 0.0,
    ) -> None:
        # Rough conservative estimate (configurable / informational only)
        est_cost = (input_tokens * 0.0000005) + (output_tokens * 0.000002)
        rec = UsageRecord(
            meeting_id=meeting_id,
            model=model,
            operation=operation,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            audio_seconds=audio_seconds,
            estimated_cost_usd=round(est_cost, 6),
        )
        db.add(rec)
        await db.commit()
