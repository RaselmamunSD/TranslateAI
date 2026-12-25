"""Automated tests for the AI Interview Assistant module."""

from __future__ import annotations

import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.schemas.interview import CandidateProfileIn, EmploymentItem
from app.services.interview import (
    CandidateProfileService,
    InterviewAudioService,
    InterviewContextService,
    QuestionDetectionService,
    extract_text_from_bytes,
    heuristic_parse_resume,
)


def test_question_detection_filters_chatter_and_duplicates() -> None:
    detector = QuestionDetectionService(dedupe_window_sec=60.0)
    assert detector.ingest_transcript("um okay thanks", is_final=True) is None
    assert detector.ingest_transcript("can you hear me", is_final=True) is None

    q1 = detector.ingest_transcript(
        "How do you handle database migrations safely in Django?", is_final=True
    )
    assert q1 is not None
    assert q1.is_follow_up is False

    # Exact duplicate within window must be dropped
    dup = detector.ingest_transcript(
        "How do you handle database migrations safely in Django?", is_final=True
    )
    assert dup is None

    # Follow-up question is recognized cleanly
    fu = detector.ingest_transcript("And how do you roll back a bad migration?", is_final=True)
    assert fu is not None
    assert fu.is_follow_up is True


def test_question_detection_buffers_incomplete_fragment() -> None:
    detector = QuestionDetectionService()
    partial = detector.ingest_transcript(
        "Can you explain how Docker networking works with", is_final=True
    )
    assert partial is None
    completed = detector.ingest_transcript("Kubernetes pods?", is_final=True)
    assert completed is not None
    assert "Docker networking" in completed.text
    assert "Kubernetes pods" in completed.text


def test_context_memory_window_and_consistency_warnings() -> None:
    ctx = InterviewContextService(window_size=2)
    ctx.add_turn("Q1", "A1")
    ctx.add_turn("Q2", "A2")
    ctx.add_turn("Q3", "A3", is_follow_up=True)
    turns = ctx.recent_turns()
    assert len(turns) == 2
    assert turns[0].question == "Q2"
    assert "Follow-up" in ctx.build_context_summary()

    profile = CandidateProfileIn(
        professional_title="Python Backend Developer",
        years_experience=2.0,
        technical_skills=["Python", "FastAPI"],
        certifications=[],
        employment_history=[],
    )
    warnings = ctx.check_profile_consistency(
        "Tell me about your previous project.",
        "I have 6 years of experience and I am AWS certified.",
        profile,
    )
    assert len(warnings) >= 2
    assert any("years" in w.lower() for w in warnings)
    assert any("certification" in w.lower() for w in warnings)


def test_resume_parser_txt_docx_and_heuristic() -> None:
    sample_txt = (
        "Rasel Mamun\n"
        "Senior Backend Developer\n"
        "4 years of experience building APIs with Python, FastAPI, Django, PostgreSQL, Docker, and AWS.\n"
        "https://github.com/exampledev\n"
    )
    parsed_txt = extract_text_from_bytes("resume.txt", sample_txt.encode("utf-8"))
    draft = heuristic_parse_resume("resume.txt", parsed_txt)
    assert draft.full_name == "Rasel Mamun"
    assert draft.years_experience == 4.0
    assert "FastAPI" in draft.technical_skills
    assert "PostgreSQL" in draft.technical_skills
    assert draft.github_url == "https://github.com/exampledev"

    # Build an in-memory DOCX resume and parse it
    doc = Document()
    doc.add_paragraph("Jane Doe")
    doc.add_paragraph("DevOps Engineer using Kubernetes and Terraform")
    buf = io.BytesIO()
    doc.save(buf)
    docx_text = extract_text_from_bytes("cv.docx", buf.getvalue())
    assert "Kubernetes" in docx_text

    # Minimal projection omits personal full_name/github links
    summary = CandidateProfileService.build_minimal_prompt_summary(
        CandidateProfileIn(
            full_name="Private Name",
            professional_title="Backend Engineer",
            years_experience=3,
            technical_skills=["FastAPI"],
            employment_history=[EmploymentItem(company="Acme", role="Dev", duration="2023-2025")],
        )
    )
    assert "Private Name" not in summary
    assert "FastAPI" in summary


def test_interview_audio_service_is_receive_only() -> None:
    # Verify no output/playback methods exist on InterviewAudioService
    assert not hasattr(InterviewAudioService, "play_outgoing_en")
    assert not hasattr(InterviewAudioService, "write_pcm24k")


@pytest.mark.asyncio
async def test_profile_resume_upload_and_session_lifecycle(client: AsyncClient) -> None:
    # Save & reload candidate profile
    save = await client.put(
        "/api/v1/interview/profile",
        json={
            "full_name": "Test Candidate",
            "professional_title": "Python Developer",
            "years_experience": 3,
            "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_answer_length": "short",
        },
    )
    assert save.status_code == 200
    assert save.json()["professional_title"] == "Python Developer"

    # Upload TXT resume draft for review
    upload = await client.post(
        "/api/v1/interview/profile/upload-resume",
        files={
            "file": (
                "resume.txt",
                b"Ali Khan\nDevOps Engineer\n3 years of experience with Docker and AWS.\n",
                "text/plain",
            )
        },
    )
    assert upload.status_code == 200
    assert "Docker" in upload.json()["suggested_profile"]["technical_skills"]

    # Reject unsupported file extension
    bad_upload = await client.post(
        "/api/v1/interview/profile/upload-resume",
        files={"file": ("resume.exe", b"nope", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    # Consent gate must block session start without consent
    denied = await client.post(
        "/api/v1/interview/sessions/start",
        json={"title": "Blocked", "user_consent_granted": False},
    )
    assert denied.status_code == 403

    # Start with consent + opt-in storage + AI answers disabled (transcript-only practice)
    started = await client.post(
        "/api/v1/interview/sessions/start",
        json={
            "title": "FastAPI Practice",
            "interview_type": "fastapi",
            "target_role": "Backend Engineer",
            "user_consent_granted": True,
            "store_transcripts": True,
            "ai_answers_enabled": False,
        },
    )
    assert started.status_code == 200
    sid = started.json()["session_id"]
    assert started.json()["active"] is True

    # Manual question works even when AI answers disabled (records question without generating)
    mq = await client.post(
        "/api/v1/interview/questions/manual",
        json={"question": "What is dependency injection in FastAPI?"},
    )
    assert mq.status_code == 200
    assert mq.json()["answer_english"] == ""

    paused = await client.post("/api/v1/interview/sessions/pause")
    assert paused.json()["detection_paused"] is True

    resumed = await client.post("/api/v1/interview/sessions/resume")
    assert resumed.json()["detection_paused"] is False

    stopped = await client.post("/api/v1/interview/sessions/stop")
    assert stopped.json()["active"] is False

    # History CRUD
    listing = await client.get("/api/v1/interview/sessions")
    assert listing.status_code == 200
    assert any(s["id"] == sid for s in listing.json())

    deleted = await client.delete(f"/api/v1/interview/sessions/{sid}")
    assert deleted.status_code == 200


def test_websocket_interview_events(app_instance) -> None:
    with TestClient(app_instance) as tc, tc.websocket_connect("/ws/live") as ws:
        msg1 = ws.receive_json()
        assert msg1["type"] == "session_state"
        msg2 = ws.receive_json()
        assert msg2["type"] == "interview_state"
        assert msg2["data"]["active"] is False
        msg3 = ws.receive_json()
        assert msg3["type"] == "health_snapshot"

        ws.send_json({"action": "interview_pause"})
        updated = ws.receive_json()
        assert updated["type"] == "interview_state"
        assert updated["data"]["detection_paused"] is True
