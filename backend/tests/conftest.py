"""Pytest fixtures for LinguaBridge AI backend tests."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Ensure isolated in-memory test config before importing app
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["AUDIO_ALLOW_SYSTEM_MOCK_FALLBACK"] = "true"

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    db_path = tmp_path / "test_linguabridge.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        redis_url="",
        gemini_api_key="",
        audio_allow_system_mock_fallback=True,
        rate_limit_requests_per_minute=2000,
    )


@pytest_asyncio.fixture
async def client(test_settings: Settings) -> AsyncGenerator[AsyncClient, None]:
    app = create_app(override_settings=test_settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


@pytest.fixture
def app_instance(test_settings: Settings):
    return create_app(override_settings=test_settings)
