"""Tests for health and audio device discovery APIs."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "audio_backend" in body
    assert "components" in body


@pytest.mark.asyncio
async def test_audio_devices_and_recommendation(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/audio/devices")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["devices"], list)
    assert len(body["devices"]) >= 1
    assert "recommendation" in body
    assert "meeting_app_mic_instruction" in body["recommendation"]


@pytest.mark.asyncio
async def test_audio_device_test_tone(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/audio/test", json={"target": "headphones", "frequency_hz": 440}
    )
    assert resp.status_code == 200
    assert resp.json()["target"] == "headphones"
