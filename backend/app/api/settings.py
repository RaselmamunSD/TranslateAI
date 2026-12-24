"""Application settings API endpoints (safe masking of API key)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.schemas import AppSettingsOut, AppSettingsUpdate, GeminiKeyUpdateRequest

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("", response_model=AppSettingsOut)
async def get_settings_api(request: Request, db: AsyncSession = Depends(get_db)) -> AppSettingsOut:
    svc = request.app.state.settings_service
    row = await svc.get_or_create(db)
    return cast(AppSettingsOut, svc.to_schema(row))


@router.patch("", response_model=AppSettingsOut)
async def update_settings_api(
    payload: AppSettingsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AppSettingsOut:
    svc = request.app.state.settings_service
    out = cast(AppSettingsOut, await svc.update(db, payload))
    # Apply live audio gain/speed changes immediately if meeting is running
    orch = request.app.state.orchestrator
    if payload.input_gain is not None:
        orch.input_service.set_input_gain(payload.input_gain)
    if payload.outgoing_gain is not None or payload.incoming_gain is not None:
        orch.output_service.set_gains(out.outgoing_gain, out.incoming_gain)
    if payload.speech_speed is not None:
        orch.output_service.set_speed(payload.speech_speed)
    if payload.vad_mode is not None:
        orch.runtime.vad_mode = payload.vad_mode
    return out


@router.put("/gemini-key", response_model=AppSettingsOut)
async def save_gemini_key(
    payload: GeminiKeyUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AppSettingsOut:
    return cast(
        AppSettingsOut,
        await request.app.state.settings_service.set_gemini_api_key(db, payload.api_key),
    )


@router.delete("/gemini-key", response_model=AppSettingsOut)
async def clear_gemini_key(request: Request, db: AsyncSession = Depends(get_db)) -> AppSettingsOut:
    return cast(
        AppSettingsOut,
        await request.app.state.settings_service.clear_gemini_api_key(db),
    )
