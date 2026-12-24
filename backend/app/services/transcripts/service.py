"""Transcript storage, search, correction, and deletion service (consent-gated)."""

from __future__ import annotations

import json

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models import MeetingSession, TranscriptEntry
from app.schemas import TranscriptEntryOut


def entry_to_out(entry: TranscriptEntry) -> TranscriptEntryOut:
    flags: list[str] = []
    if entry.warning_flags_json:
        try:
            flags = [str(x) for x in json.loads(entry.warning_flags_json)]
        except json.JSONDecodeError:
            flags = []
    return TranscriptEntryOut(
        id=entry.id,
        meeting_id=entry.meeting_id,
        direction=entry.direction,
        speaker=entry.speaker,
        source_language=entry.source_language,
        target_language=entry.target_language,
        source_text=entry.source_text,
        translated_text=entry.translated_text,
        corrected_text=entry.corrected_text,
        confidence=entry.confidence,
        latency_ms=entry.latency_ms,
        warning_flags=flags,
        is_final=entry.is_final,
        created_at=entry.created_at,
    )


class TranscriptService:
    """CRUD & search for opt-in persisted meeting transcripts."""

    async def save_entry(
        self,
        db: AsyncSession,
        *,
        meeting_id: str,
        direction: str,
        speaker: str,
        source_language: str,
        target_language: str,
        source_text: str,
        translated_text: str,
        confidence: float = 1.0,
        latency_ms: float = 0.0,
        warning_flags: list[str] | None = None,
        is_final: bool = True,
    ) -> TranscriptEntry:
        entry = TranscriptEntry(
            meeting_id=meeting_id,
            direction=direction,
            speaker=speaker,
            source_language=source_language,
            target_language=target_language,
            source_text=source_text,
            translated_text=translated_text,
            confidence=confidence,
            latency_ms=latency_ms,
            warning_flags_json=json.dumps(warning_flags or []),
            is_final=is_final,
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)
        return entry

    async def list_for_meeting(
        self,
        db: AsyncSession,
        meeting_id: str,
        search: str | None = None,
    ) -> list[TranscriptEntry]:
        stmt = select(TranscriptEntry).where(TranscriptEntry.meeting_id == meeting_id)
        if search and search.strip():
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    TranscriptEntry.source_text.ilike(like),
                    TranscriptEntry.translated_text.ilike(like),
                    TranscriptEntry.corrected_text.ilike(like),
                )
            )
        stmt = stmt.order_by(TranscriptEntry.created_at.asc())
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def update_correction(
        self,
        db: AsyncSession,
        entry_id: str,
        corrected_text: str,
    ) -> TranscriptEntry:
        entry = await db.get(TranscriptEntry, entry_id)
        if not entry:
            raise NotFoundError("Transcript entry not found")
        entry.corrected_text = corrected_text.strip()
        await db.commit()
        await db.refresh(entry)
        return entry

    async def delete_all(self, db: AsyncSession) -> int:
        res = await db.execute(delete(TranscriptEntry))
        await db.execute(delete(MeetingSession))
        await db.commit()
        return int(getattr(res, "rowcount", 0) or 0)
