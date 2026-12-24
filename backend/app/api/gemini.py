"""Gemini voices catalog, connection test, and text fallback translation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models import GlossaryTerm
from app.schemas import (
    GeminiTestResponse,
    TextTranslateRequest,
    TextTranslateResponse,
    VoiceOptionOut,
)
from app.services.gemini.voices import SUPPORTED_GEMINI_VOICES
from app.services.translation.guardrails import analyze_translation_safety

router = APIRouter(prefix="/api/v1/gemini", tags=["Gemini AI"])


@router.get("/voices", response_model=list[VoiceOptionOut])
async def list_voices() -> list[VoiceOptionOut]:
    return [VoiceOptionOut(**v) for v in SUPPORTED_GEMINI_VOICES]


@router.post("/test", response_model=GeminiTestResponse)
async def test_gemini_connection(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> GeminiTestResponse:
    svc = request.app.state.settings_service
    cfg = await svc.get_or_create(db)
    api_key, _ = svc.resolve_gemini_api_key(cfg)
    result = await request.app.state.gemini_fallback.test_connection(api_key, model=cfg.text_model)
    return GeminiTestResponse(**result)  # type: ignore[arg-type]


@router.post("/translate-text", response_model=TextTranslateResponse)
async def translate_text_fallback(
    payload: TextTranslateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TextTranslateResponse:
    svc = request.app.state.settings_service
    cfg = await svc.get_or_create(db)
    api_key, _ = svc.resolve_gemini_api_key(cfg)
    glossary_rows = list((await db.execute(select(GlossaryTerm))).scalars().all())
    glossary = [
        {
            "term": g.term,
            "preferred_translation": g.preferred_translation,
            "preserve_exact": g.preserve_exact,
        }
        for g in glossary_rows
    ]
    res = await request.app.state.gemini_fallback.translate_text(
        api_key=api_key,
        text=payload.text,
        source_language=payload.source_language,
        target_language=payload.target_language,
        tone=payload.tone.value,
        improve_grammar=payload.improve_grammar,
        model=cfg.text_model,
        glossary=glossary,
    )
    translated = str(res["translated_text"])
    report = analyze_translation_safety(
        payload.text,
        translated,
        preview_sensitive_info=cfg.preview_sensitive_info,
        warn_uncertain_numbers=cfg.warn_uncertain_numbers,
    )
    await request.app.state.orchestrator.meeting_service.record_usage(
        db,
        meeting_id=None,
        model=str(res["model"]),
        operation="fallback_text",
        input_tokens=int(res["input_tokens"]),  # type: ignore[arg-type]
        output_tokens=int(res["output_tokens"]),  # type: ignore[arg-type]
    )
    if payload.deliver_tts and not report.requires_preview:
        await request.app.state.orchestrator.deliver_approved_preview(translated)

    return TextTranslateResponse(
        source_text=payload.text,
        translated_text=translated,
        source_language=payload.source_language,
        target_language=payload.target_language,
        model=str(res["model"]),
        latency_ms=float(res["latency_ms"]),  # type: ignore[arg-type]
        warnings=report.warnings,
        requires_preview=report.requires_preview,
        has_commitment_risk=report.has_commitment_risk,
        uncertain_numbers=report.uncertain_numbers,
        input_tokens=int(res["input_tokens"]),  # type: ignore[arg-type]
        output_tokens=int(res["output_tokens"]),  # type: ignore[arg-type]
    )
