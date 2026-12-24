"""Tests for settings persistence, API key masking, security, glossary, meetings, and exports."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.security import SecretVault, mask_api_key
from app.services.error_recovery import BackoffPolicy


def test_api_key_masking_and_vault() -> None:
    secret = "AIzaSyTestSecretKey1234567890"
    assert secret not in mask_api_key(secret)
    assert mask_api_key(secret).startswith("AIza")
    vault = SecretVault("my-local-test-passphrase")
    enc = vault.encrypt(secret)
    assert enc != secret
    assert vault.decrypt(enc) == secret


def test_backoff_policy_growth_and_cap() -> None:
    policy = BackoffPolicy(base_delay_sec=1.0, max_delay_sec=8.0, jitter_ratio=0.0)
    assert policy.delay_for_attempt(0) == 1.0
    assert policy.delay_for_attempt(1) == 2.0
    assert policy.delay_for_attempt(5) == 8.0


@pytest.mark.asyncio
async def test_settings_never_expose_plaintext_gemini_key(client: AsyncClient) -> None:
    secret = "AIzaSySuperSecretValue987654"
    save = await client.put("/api/v1/settings/gemini-key", json={"api_key": secret})
    assert save.status_code == 200
    body = save.json()
    assert body["gemini_key_configured"] is True
    assert secret not in str(body)
    assert body["gemini_key_source"] == "stored"

    cleared = await client.delete("/api/v1/settings/gemini-key")
    assert cleared.status_code == 200
    assert cleared.json()["gemini_key_configured"] is False


@pytest.mark.asyncio
async def test_glossary_seed_create_update_delete(client: AsyncClient) -> None:
    seeded = await client.post("/api/v1/glossary/seed")
    assert seeded.status_code == 200
    assert any(t["term"] == "FastAPI" for t in seeded.json())

    created = await client.post(
        "/api/v1/glossary",
        json={"term": "GraphQL", "preferred_translation": "GraphQL", "category": "api"},
    )
    assert created.status_code == 201
    tid = created.json()["id"]

    patched = await client.patch(f"/api/v1/glossary/{tid}", json={"notes": "Query language"})
    assert patched.status_code == 200
    assert patched.json()["notes"] == "Query language"

    deleted = await client.delete(f"/api/v1/glossary/{tid}")
    assert deleted.status_code == 200


@pytest.mark.asyncio
async def test_meeting_requires_consent_and_exports_all_formats(client: AsyncClient) -> None:
    # Consent gate must block start when user_consent_granted=False
    denied = await client.post(
        "/api/v1/meetings/start",
        json={"title": "Blocked", "user_consent_granted": False},
    )
    assert denied.status_code == 403

    # Allowed with consent & explicit opt-in storage
    started = await client.post(
        "/api/v1/meetings/start",
        json={
            "title": "Upwork Discovery Call",
            "platform": "zoom",
            "mode": "transcript_only",
            "user_consent_granted": True,
            "client_consent_confirmed": True,
            "store_transcripts": True,
        },
    )
    assert started.status_code == 200
    mid = started.json()["meeting_id"]
    assert started.json()["active"] is True

    paused = await client.post("/api/v1/meetings/pause")
    assert paused.json()["paused"] is True

    resumed = await client.post("/api/v1/meetings/resume")
    assert resumed.json()["paused"] is False

    stopped = await client.post("/api/v1/meetings/stop")
    assert stopped.json()["active"] is False

    # Verify history and TXT/MD/PDF/DOCX exports
    listing = await client.get("/api/v1/meetings")
    assert listing.status_code == 200
    assert any(m["id"] == mid for m in listing.json())

    for fmt in ("txt", "md", "pdf", "docx"):
        exp = await client.get(f"/api/v1/meetings/{mid}/export?format={fmt}")
        assert exp.status_code == 200
        assert len(exp.content) > 20

    # Delete all data privacy wipe
    wipe = await client.delete("/api/v1/privacy/all-data")
    assert wipe.status_code == 200
    assert (await client.get("/api/v1/meetings")).json() == []


@pytest.mark.asyncio
async def test_privacy_defaults_disabled_by_default(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["store_transcripts_by_default"] is False
    assert data["record_audio_by_default"] is False
    assert data["voice_cloning_enabled"] is False


@pytest.mark.asyncio
async def test_gemini_voices_and_unconfigured_test(client: AsyncClient) -> None:
    voices = await client.get("/api/v1/gemini/voices")
    assert voices.status_code == 200
    assert any(v["name"] == "Kore" for v in voices.json())

    test_resp = await client.post("/api/v1/gemini/test")
    assert test_resp.status_code == 200
    assert test_resp.json()["configured"] is False
