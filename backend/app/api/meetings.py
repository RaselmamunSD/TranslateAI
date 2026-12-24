"""Meeting lifecycle, live controls, history, summary, and export endpoints."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConsentRequiredError, NotFoundError
from app.database.session import get_db
from app.models import MeetingSession
from app.schemas import (
    LiveSessionStateOut,
    MeetingControlRequest,
    MeetingDetailOut,
    MeetingSessionOut,
    MeetingStartRequest,
    StatusMessage,
)
from app.services.meetings.session_manager import meeting_to_out
from app.services.transcripts.exporter import export_meeting

router = APIRouter(prefix="/api/v1/meetings", tags=["Meetings"])


@router.get("/state", response_model=LiveSessionStateOut)
async def get_live_state(request: Request) -> LiveSessionStateOut:
    return cast(LiveSessionStateOut, request.app.state.orchestrator.get_state())


@router.post("/start", response_model=LiveSessionStateOut)
async def start_meeting(payload: MeetingStartRequest, request: Request) -> LiveSessionStateOut:
    return cast(
        LiveSessionStateOut,
        await request.app.state.orchestrator.start_meeting(payload),
    )


@router.post("/stop", response_model=LiveSessionStateOut)
async def stop_meeting(request: Request) -> LiveSessionStateOut:
    return cast(LiveSessionStateOut, await request.app.state.orchestrator.stop_meeting())


@router.post("/pause", response_model=LiveSessionStateOut)
async def pause_meeting(request: Request) -> LiveSessionStateOut:
    return cast(LiveSessionStateOut, await request.app.state.orchestrator.pause())


@router.post("/resume", response_model=LiveSessionStateOut)
async def resume_meeting(request: Request) -> LiveSessionStateOut:
    return cast(LiveSessionStateOut, await request.app.state.orchestrator.resume())


@router.patch("/controls", response_model=LiveSessionStateOut)
async def update_controls(payload: MeetingControlRequest, request: Request) -> LiveSessionStateOut:
    return cast(
        LiveSessionStateOut,
        await request.app.state.orchestrator.update_controls(
            mode=payload.mode.value if payload.mode else None,
            tone=payload.tone.value if payload.tone else None,
            mute_outgoing_tts=payload.mute_outgoing_tts,
            mute_incoming_tts=payload.mute_incoming_tts,
            push_to_talk_active=payload.push_to_talk_active,
            auto_delivery_enabled=payload.auto_delivery_enabled,
        ),
    )


@router.get("", response_model=list[MeetingSessionOut])
async def list_meetings(
    request: Request,
    search: str | None = Query(default=None),
    platform: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> list[MeetingSessionOut]:
    rows = await request.app.state.orchestrator.meeting_service.list_meetings(
        db, search=search, platform=platform, limit=limit
    )
    return [meeting_to_out(r) for r in rows]


@router.get("/{meeting_id}", response_model=MeetingDetailOut)
async def get_meeting_detail(
    meeting_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MeetingDetailOut:
    return cast(
        MeetingDetailOut,
        await request.app.state.orchestrator.meeting_service.get_detail(db, meeting_id),
    )


@router.delete("/{meeting_id}", response_model=StatusMessage)
async def delete_meeting(
    meeting_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> StatusMessage:
    await request.app.state.orchestrator.meeting_service.delete_meeting(db, meeting_id)
    return StatusMessage(message="Meeting deleted.")


@router.delete("", response_model=StatusMessage)
async def delete_all_meetings(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> StatusMessage:
    await request.app.state.orchestrator.meeting_service.delete_all(db)
    return StatusMessage(message="All meeting history and transcripts permanently deleted.")


@router.post("/{meeting_id}/summary", response_model=MeetingSessionOut)
async def generate_summary(
    meeting_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> MeetingSessionOut:
    meeting = await db.get(MeetingSession, meeting_id)
    if not meeting:
        raise NotFoundError("Meeting session not found")
    if not meeting.user_consent_granted:
        raise ConsentRequiredError("Consent is required before generating an AI meeting summary.")
    entries = await request.app.state.orchestrator.transcript_service.list_for_meeting(
        db, meeting_id
    )
    lines = [
        f"{'User' if e.speaker == 'user' else 'Client'}: {e.corrected_text or e.translated_text}"
        for e in entries
    ]
    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    result = await request.app.state.gemini_fallback.generate_meeting_summary(
        api_key=api_key,
        transcript_lines=lines,
        model=cfg.text_model,
    )
    updated = await request.app.state.orchestrator.meeting_service.save_summary(
        db,
        meeting_id,
        summary=str(result["summary"]),
        action_items=list(result["action_items"]),  # type: ignore[arg-type]
        extracted_terms=list(result["extracted_terms"]),  # type: ignore[arg-type]
    )
    return meeting_to_out(updated)


@router.get("/{meeting_id}/export")
async def export_meeting_transcript(
    meeting_id: str,
    request: Request,
    format: str = Query(default="md", pattern="^(txt|md|markdown|pdf|docx)$"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    meeting = await db.get(MeetingSession, meeting_id)
    if not meeting:
        raise NotFoundError("Meeting session not found")
    entries = await request.app.state.orchestrator.transcript_service.list_for_meeting(
        db, meeting_id
    )
    data, media_type, ext = export_meeting(meeting, entries, format)
    safe_title = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in meeting.title)[:60]
    filename = f"linguabridge_{safe_title or 'meeting'}.{ext}"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
