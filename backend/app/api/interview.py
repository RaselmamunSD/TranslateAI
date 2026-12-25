"""REST API endpoints for the AI Interview Assistant module."""

from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import LinguaBridgeError
from app.database.session import get_db
from app.schemas.common import StatusMessage
from app.schemas.interview import (
    AnswerTransformRequest,
    CandidateProfileIn,
    CandidateProfileOut,
    InterviewControlsRequest,
    InterviewLiveStateOut,
    InterviewSessionDetailOut,
    InterviewSessionOut,
    InterviewSessionStartRequest,
    ManualQuestionRequest,
    MockEvaluateRequest,
    MockQuestionRequest,
    MockSummaryRequest,
    ResumeParseDraftOut,
)

router = APIRouter(prefix="/api/v1/interview", tags=["AI Interview Assistant"])

_MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB limit


# --- Candidate Profile & Resume Upload ---


@router.get("/profile", response_model=CandidateProfileOut)
async def get_candidate_profile(
    request: Request, db: AsyncSession = Depends(get_db)
) -> CandidateProfileOut:
    mgr = request.app.state.interview_manager
    row = await mgr.profile_service.get_or_create(db)
    return cast(CandidateProfileOut, mgr.profile_service.to_schema(row))


@router.put("/profile", response_model=CandidateProfileOut)
async def save_candidate_profile(
    payload: CandidateProfileIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> CandidateProfileOut:
    mgr = request.app.state.interview_manager
    saved = cast(CandidateProfileOut, await mgr.profile_service.save(db, payload))
    mgr.runtime.profile_snapshot = payload
    return saved


@router.post("/profile/upload-resume", response_model=ResumeParseDraftOut)
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> ResumeParseDraftOut:
    filename = file.filename or "resume.txt"
    if not filename.lower().endswith((".pdf", ".docx", ".txt", ".md")):
        raise LinguaBridgeError(
            "Unsupported file type. Upload a PDF, DOCX, or TXT resume.",
            status_code=400,
        )
    content = await file.read()
    if len(content) > _MAX_RESUME_BYTES:
        raise LinguaBridgeError("Resume file exceeds 5 MB limit.", status_code=413)

    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    try:
        return cast(
            ResumeParseDraftOut,
            await request.app.state.interview_manager.resume_parser.parse(
                filename=filename,
                content=content,
                api_key=api_key,
                text_model=cfg.text_model,
            ),
        )
    except ValueError as exc:
        raise LinguaBridgeError(str(exc), status_code=400) from exc


# --- Live Interview Session Lifecycle ---


@router.get("/state", response_model=InterviewLiveStateOut)
async def get_interview_state(request: Request) -> InterviewLiveStateOut:
    return cast(InterviewLiveStateOut, request.app.state.interview_manager.get_state())


@router.post("/sessions/start", response_model=InterviewLiveStateOut)
async def start_interview_session(
    payload: InterviewSessionStartRequest,
    request: Request,
) -> InterviewLiveStateOut:
    return cast(
        InterviewLiveStateOut,
        await request.app.state.interview_manager.start_session(payload),
    )


@router.post("/sessions/stop", response_model=InterviewLiveStateOut)
async def stop_interview_session(request: Request) -> InterviewLiveStateOut:
    return cast(
        InterviewLiveStateOut,
        await request.app.state.interview_manager.stop_session(),
    )


@router.post("/sessions/pause", response_model=InterviewLiveStateOut)
async def pause_interview_detection(request: Request) -> InterviewLiveStateOut:
    return cast(
        InterviewLiveStateOut,
        await request.app.state.interview_manager.pause_detection(),
    )


@router.post("/sessions/resume", response_model=InterviewLiveStateOut)
async def resume_interview_detection(request: Request) -> InterviewLiveStateOut:
    return cast(
        InterviewLiveStateOut,
        await request.app.state.interview_manager.resume_detection(),
    )


@router.patch("/sessions/controls", response_model=InterviewLiveStateOut)
async def update_interview_controls(
    payload: InterviewControlsRequest,
    request: Request,
) -> InterviewLiveStateOut:
    return cast(
        InterviewLiveStateOut,
        await request.app.state.interview_manager.update_controls(payload),
    )


# --- Manual Question, Transform & Cancel ---


@router.post("/questions/manual")
async def submit_manual_question(
    payload: ManualQuestionRequest,
    request: Request,
) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        await request.app.state.interview_manager.submit_manual_question(payload.question),
    )


@router.post("/answers/cancel", response_model=StatusMessage)
async def cancel_answer_generation(request: Request) -> StatusMessage:
    await request.app.state.interview_manager.cancel_generation()
    return StatusMessage(message="Active answer generation cancelled.")


@router.post("/answers/transform")
async def transform_answer(
    payload: AnswerTransformRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    mgr = request.app.state.interview_manager
    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    prof_schema = mgr.profile_service.to_schema(await mgr.profile_service.get_or_create(db))
    profile_in = CandidateProfileIn(**prof_schema.model_dump(exclude={"updated_at"}))
    tone = payload.tone.value if payload.tone else mgr.runtime.tone
    return cast(
        dict[str, Any],
        await mgr.answer_service.transform_answer(
            api_key=api_key,
            action=payload.action.value,
            question=payload.question,
            current_answer=payload.current_answer,
            tone=tone,
            profile=profile_in,
            model=cfg.text_model,
        ),
    )


# --- Mock Interview Mode ---


@router.post("/mock/next-question")
async def mock_next_question(
    payload: MockQuestionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    mgr = request.app.state.interview_manager
    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    prof_schema = mgr.profile_service.to_schema(await mgr.profile_service.get_or_create(db))
    profile_in = CandidateProfileIn(**prof_schema.model_dump(exclude={"updated_at"}))
    return cast(
        dict[str, Any],
        await mgr.answer_service.generate_mock_question(
            api_key=api_key,
            interview_type=payload.interview_type.value,
            target_role=payload.target_role,
            job_description=payload.job_description,
            difficulty=payload.difficulty,
            previous_questions=payload.previous_questions,
            profile=profile_in,
            model=cfg.text_model,
        ),
    )


@router.post("/mock/evaluate")
async def mock_evaluate_answer(
    payload: MockEvaluateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    mgr = request.app.state.interview_manager
    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    prof_schema = mgr.profile_service.to_schema(await mgr.profile_service.get_or_create(db))
    profile_in = CandidateProfileIn(**prof_schema.model_dump(exclude={"updated_at"}))
    return cast(
        dict[str, Any],
        await mgr.answer_service.evaluate_mock_answer(
            api_key=api_key,
            question=payload.question,
            candidate_answer=payload.candidate_answer,
            interview_type=payload.interview_type.value,
            target_role=payload.target_role,
            profile=profile_in,
            model=cfg.text_model,
        ),
    )


@router.post("/mock/summary")
async def mock_summary(
    payload: MockSummaryRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    mgr = request.app.state.interview_manager
    cfg = await request.app.state.settings_service.get_or_create(db)
    api_key, _ = request.app.state.settings_service.resolve_gemini_api_key(cfg)
    return cast(
        dict[str, Any],
        await mgr.answer_service.generate_mock_summary(
            api_key=api_key,
            interview_type=payload.interview_type.value,
            target_role=payload.target_role,
            qa_pairs=payload.qa_pairs,
            model=cfg.text_model,
        ),
    )


# --- History CRUD ---


@router.get("/sessions", response_model=list[InterviewSessionOut])
async def list_interview_sessions(request: Request) -> list[InterviewSessionOut]:
    return cast(
        list[InterviewSessionOut],
        await request.app.state.interview_manager.list_sessions(),
    )


@router.get("/sessions/{session_id}", response_model=InterviewSessionDetailOut)
async def get_interview_session_detail(
    session_id: str, request: Request
) -> InterviewSessionDetailOut:
    return cast(
        InterviewSessionDetailOut,
        await request.app.state.interview_manager.get_session_detail(session_id),
    )


@router.delete("/sessions/{session_id}", response_model=StatusMessage)
async def delete_interview_session(session_id: str, request: Request) -> StatusMessage:
    await request.app.state.interview_manager.delete_session(session_id)
    return StatusMessage(message="Interview session deleted.")


@router.delete("/sessions", response_model=StatusMessage)
async def delete_all_interview_sessions(request: Request) -> StatusMessage:
    await request.app.state.interview_manager.delete_all_sessions()
    return StatusMessage(message="All interview history deleted.")
