"""Token usage and estimated cost analytics endpoints."""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models import MeetingSession, UsageRecord
from app.schemas import UsageSummaryOut

router = APIRouter(prefix="/api/v1/usage", tags=["Usage"])


@router.get("", response_model=UsageSummaryOut)
async def get_usage_summary(db: AsyncSession = Depends(get_db)) -> UsageSummaryOut:
    records = list(
        (await db.execute(select(UsageRecord).order_by(UsageRecord.created_at.desc()).limit(200)))
        .scalars()
        .all()
    )
    session_count = int((await db.execute(select(func.count(MeetingSession.id)))).scalar() or 0)

    total_in = 0
    total_out = 0
    total_audio = 0.0
    total_cost = 0.0
    by_model: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": 0.0, "calls": 0}
    )

    for r in records:
        total_in += r.input_tokens
        total_out += r.output_tokens
        total_audio += r.audio_seconds
        total_cost += r.estimated_cost_usd
        m = by_model[r.model]
        m["input_tokens"] = int(m["input_tokens"]) + r.input_tokens
        m["output_tokens"] = int(m["output_tokens"]) + r.output_tokens
        m["estimated_cost_usd"] = round(float(m["estimated_cost_usd"]) + r.estimated_cost_usd, 6)
        m["calls"] = int(m["calls"]) + 1

    return UsageSummaryOut(
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_audio_seconds=round(total_audio, 1),
        total_estimated_cost_usd=round(total_cost, 6),
        session_count=session_count,
        by_model=dict(by_model),
        recent_records=[
            {
                "id": r.id,
                "model": r.model,
                "operation": r.operation,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "estimated_cost_usd": r.estimated_cost_usd,
                "created_at": r.created_at.isoformat(),
            }
            for r in records[:25]
        ],
    )
