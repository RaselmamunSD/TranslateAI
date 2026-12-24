"""Health & subsystem status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(prefix="/api/v1/health", tags=["Health"])


@router.get("")
async def health_check(request: Request) -> dict[str, object]:
    state = request.app.state
    return {
        "status": "ok",
        "app": state.settings.app_name,
        "version": state.settings.app_version,
        "env": state.settings.app_env,
        "redis_connected": state.cache.is_redis_connected,
        "ws_clients": state.ws_manager.active_count,
        "audio_backend": state.device_manager.backend.kind.value,
        "components": state.recovery.snapshot(),
    }


@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "alive"}
