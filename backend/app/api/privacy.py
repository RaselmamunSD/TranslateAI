"""Privacy, consent audit log, and full data wipe endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models import (
    ConsentAuditLog,
    InterviewSession,
    InterviewTurn,
    MeetingSession,
    TranscriptEntry,
    UsageRecord,
)
from app.schemas import ConsentLogRequest, StatusMessage

router = APIRouter(prefix="/api/v1/privacy", tags=["Privacy & Security"])


@router.get("/consent-logs")
async def list_consent_logs(
    request: Request, db: AsyncSession = Depends(get_db)
) -> list[dict[str, object]]:
    logs = await request.app.state.settings_service.list_consent_logs(db)
    return [
        {
            "id": entry.id,
            "event_type": entry.event_type,
            "scope": entry.scope,
            "granted": entry.granted,
            "details": entry.details,
            "created_at": entry.created_at.isoformat(),
        }
        for entry in logs
    ]


@router.post("/consent", response_model=StatusMessage)
async def record_consent(
    payload: ConsentLogRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> StatusMessage:
    await request.app.state.settings_service.log_consent(
        db,
        event_type=payload.event_type,
        scope=payload.scope,
        granted=payload.granted,
        details=payload.details,
    )
    return StatusMessage(message="Consent preference logged.")


@router.delete("/all-data", response_model=StatusMessage)
async def wipe_all_user_data(db: AsyncSession = Depends(get_db)) -> StatusMessage:
    await db.execute(delete(TranscriptEntry))
    await db.execute(delete(MeetingSession))
    await db.execute(delete(InterviewTurn))
    await db.execute(delete(InterviewSession))
    await db.execute(delete(UsageRecord))
    await db.execute(delete(ConsentAuditLog))
    await db.commit()
    return StatusMessage(
        message="All stored meetings, transcripts, interview history, usage logs, and consent records deleted."
    )
