"""Transcript manual correction & search endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas import TranscriptCorrectionRequest, TranscriptEntryOut
from app.services.transcripts.service import entry_to_out

router = APIRouter(prefix="/api/v1/transcripts", tags=["Transcripts"])


@router.get("/meeting/{meeting_id}", response_model=list[TranscriptEntryOut])
async def list_meeting_transcripts(
    meeting_id: str,
    request: Request,
    search: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[TranscriptEntryOut]:
    rows = await request.app.state.orchestrator.transcript_service.list_for_meeting(
        db, meeting_id, search=search
    )
    return [entry_to_out(r) for r in rows]


@router.patch("/{entry_id}", response_model=TranscriptEntryOut)
async def correct_transcript_entry(
    entry_id: str,
    payload: TranscriptCorrectionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TranscriptEntryOut:
    row = await request.app.state.orchestrator.transcript_service.update_correction(
        db, entry_id, payload.corrected_text
    )
    return entry_to_out(row)
