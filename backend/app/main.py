"""FastAPI application factory for LinguaBridge AI."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    audio,
    gemini,
    glossary,
    health,
    interview,
    meetings,
    privacy,
    transcripts,
    usage,
)
from app.api import settings as settings_api
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.security import SecretVault, SecurityMiddleware
from app.database.redis_client import CacheClient
from app.database.session import close_database, create_tables, init_database
from app.services.audio.device_manager import AudioDeviceManager
from app.services.error_recovery import ErrorRecoveryService
from app.services.gemini.fallback import GeminiFallbackService
from app.services.interview import InterviewSessionManager
from app.services.settings_service import SettingsService
from app.services.translation.orchestrator import TranslationOrchestrator
from app.websocket.manager import WebSocketManager
from app.websocket.router import router as ws_router

logger = get_logger("linguabridge.main")


def create_app(override_settings: Settings | None = None) -> FastAPI:
    cfg = override_settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_format)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        logger.info("Starting LinguaBridge AI backend", version=cfg.app_version, env=cfg.app_env)
        init_database(cfg)
        await create_tables()

        cache = CacheClient(cfg.redis_url)
        await cache.connect()

        vault = SecretVault(cfg.secret_encryption_key)
        recovery = ErrorRecoveryService()
        ws_manager = WebSocketManager()
        device_manager = AudioDeviceManager(cfg)
        settings_service = SettingsService(cfg, vault)
        gemini_fallback = GeminiFallbackService(cfg)
        orchestrator = TranslationOrchestrator(
            settings=cfg,
            device_manager=device_manager,
            settings_service=settings_service,
            recovery=recovery,
            broadcast=ws_manager.broadcast,
        )
        interview_manager = InterviewSessionManager(
            settings=cfg,
            device_manager=device_manager,
            settings_service=settings_service,
            recovery=recovery,
            broadcast=ws_manager.broadcast,
        )

        app.state.settings = cfg
        app.state.cache = cache
        app.state.vault = vault
        app.state.recovery = recovery
        app.state.ws_manager = ws_manager
        app.state.device_manager = device_manager
        app.state.settings_service = settings_service
        app.state.gemini_fallback = gemini_fallback
        app.state.orchestrator = orchestrator
        app.state.interview_manager = interview_manager

        try:
            yield
        finally:
            logger.info("Shutting down LinguaBridge AI backend")
            await interview_manager.stop_session()
            await orchestrator.stop_meeting()
            device_manager.close()
            await cache.close()
            await close_database()

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="Real-time bidirectional Bengali ↔ English AI meeting translator backend.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityMiddleware, settings=cfg)
    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(audio.router)
    app.include_router(meetings.router)
    app.include_router(interview.router)
    app.include_router(transcripts.router)
    app.include_router(glossary.router)
    app.include_router(settings_api.router)
    app.include_router(gemini.router)
    app.include_router(usage.router)
    app.include_router(privacy.router)
    app.include_router(ws_router)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {
            "name": cfg.app_name,
            "version": cfg.app_version,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()
