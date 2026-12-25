"""Central orchestrator for live AI Interview Assistant sessions and history."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from linguabridge_audio import AudioConfig, AudioLevel
from sqlalchemy import delete, select

from app.core.config import Settings
from app.core.exceptions import ConsentRequiredError, NotFoundError
from app.core.logging import get_logger
from app.database.session import get_session_factory
from app.models.interview import InterviewSession, InterviewTurn
from app.schemas.interview import (
    CandidateProfileIn,
    InterviewControlsRequest,
    InterviewLiveStateOut,
    InterviewSessionDetailOut,
    InterviewSessionOut,
    InterviewSessionStartRequest,
    InterviewTurnOut,
)
from app.services.audio.device_manager import AudioDeviceManager
from app.services.error_recovery import ErrorRecoveryService
from app.services.settings_service import SettingsService

from .answer_service import InterviewAnswerService
from .audio_service import InterviewAudioService
from .context_service import InterviewContextService
from .profile_service import CandidateProfileService
from .question_detector import QuestionDetectionService
from .resume_parser import ResumeParserService
from .transcription_service import InterviewTranscriptionService

logger = get_logger("linguabridge.interview.session")

EventBroadcaster = Callable[[dict[str, Any]], Coroutine[Any, Any, None]]


def _safe_load_json(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


def turn_to_out(row: InterviewTurn) -> InterviewTurnOut:
    return InterviewTurnOut(
        id=row.id,
        session_id=row.session_id,
        turn_index=row.turn_index,
        question_text=row.question_text,
        question_bengali=row.question_bengali,
        answer_english=row.answer_english,
        answer_bengali=row.answer_bengali,
        technical_explanation=row.technical_explanation,
        keywords=[str(x) for x in _safe_load_json(row.keywords_json, [])],
        follow_ups=[str(x) for x in _safe_load_json(row.follow_ups_json, [])],
        star_breakdown={
            str(k): str(v) for k, v in _safe_load_json(row.star_breakdown_json, {}).items()
        },
        consistency_warnings=[str(x) for x in _safe_load_json(row.consistency_warnings_json, [])],
        candidate_answer=row.candidate_answer,
        feedback=_safe_load_json(row.feedback_json, {}),
        latency_ms=round(row.latency_ms, 1),
        is_follow_up=row.is_follow_up,
        created_at=row.created_at,
    )


def session_to_out(row: InterviewSession) -> InterviewSessionOut:
    return InterviewSessionOut(
        id=row.id,
        title=row.title,
        interview_type=row.interview_type,
        target_role=row.target_role,
        job_description=row.job_description,
        display_mode=row.display_mode,
        answer_length=row.answer_length,
        tone=row.tone,
        context_window_size=row.context_window_size,
        is_mock_interview=row.is_mock_interview,
        ai_answers_enabled=row.ai_answers_enabled,
        user_consent_granted=row.user_consent_granted,
        store_transcripts=row.store_transcripts,
        status=row.status,
        started_at=row.started_at,
        ended_at=row.ended_at,
        duration_seconds=row.duration_seconds,
        summary_text=row.summary_text,
        feedback=_safe_load_json(row.feedback_json, {}),
    )


@dataclass
class InterviewRuntime:
    active: bool = False
    detection_paused: bool = False
    generating: bool = False
    session_id: str | None = None
    title: str = ""
    interview_type: str = "technical"
    target_role: str = ""
    job_description: str = ""
    display_mode: str = "learning"
    answer_length: str = "short"
    tone: str = "professional"
    context_window_size: int = 8
    is_mock_interview: bool = False
    ai_answers_enabled: bool = True
    store_transcripts: bool = False
    started_monotonic: float = 0.0
    latency_ms: float = 0.0
    live_transcript: str = ""
    turns_count: int = 0
    current_turn: dict[str, Any] | None = None
    profile_snapshot: CandidateProfileIn = field(default_factory=CandidateProfileIn)
    api_key: str = ""
    text_model: str = "gemini-2.5-flash"


class InterviewSessionManager:
    """Coordinates live interview listening, question detection, streaming answers & history."""

    def __init__(
        self,
        settings: Settings,
        device_manager: AudioDeviceManager,
        settings_service: SettingsService,
        recovery: ErrorRecoveryService,
        broadcast: EventBroadcaster,
    ) -> None:
        self.settings = settings
        self.device_manager = device_manager
        self.settings_service = settings_service
        self.recovery = recovery
        self.broadcast = broadcast

        self.profile_service = CandidateProfileService()
        self.resume_parser = ResumeParserService()
        self.answer_service = InterviewAnswerService(settings)
        self.detector = QuestionDetectionService()
        self.context = InterviewContextService(window_size=8)
        self.runtime = InterviewRuntime()

        self.audio_service = InterviewAudioService(
            backend=device_manager.backend,
            on_pcm=self._on_audio_chunk,
        )
        self.transcription_service = InterviewTranscriptionService(
            settings=settings,
            recovery=recovery,
            on_transcript=self._on_transcript_chunk,
            on_status=self._on_transcription_status,
        )
        self._generation_task: asyncio.Task[None] | None = None

    def get_state(self) -> InterviewLiveStateOut:
        duration = 0
        if self.runtime.active and self.runtime.started_monotonic > 0:
            duration = int(time.monotonic() - self.runtime.started_monotonic)
        return InterviewLiveStateOut(
            active=self.runtime.active,
            detection_paused=self.runtime.detection_paused,
            generating=self.runtime.generating,
            session_id=self.runtime.session_id,
            title=self.runtime.title or None,
            interview_type=self.runtime.interview_type,
            target_role=self.runtime.target_role,
            display_mode=self.runtime.display_mode,
            answer_length=self.runtime.answer_length,
            tone=self.runtime.tone,
            context_window_size=self.runtime.context_window_size,
            is_mock_interview=self.runtime.is_mock_interview,
            ai_answers_enabled=self.runtime.ai_answers_enabled,
            audio_status="active" if self.audio_service.is_active else "idle",
            transcription_status=self.transcription_service.status,
            duration_seconds=duration,
            latency_ms=round(self.runtime.latency_ms, 1),
            live_transcript=self.runtime.live_transcript,
            current_turn=self.runtime.current_turn,
            turns_count=self.runtime.turns_count,
        )

    async def start_session(self, payload: InterviewSessionStartRequest) -> InterviewLiveStateOut:
        if self.settings.privacy_require_consent and not payload.user_consent_granted:
            raise ConsentRequiredError(
                "Please confirm audio processing consent before starting the Interview Assistant."
            )
        if self.runtime.active:
            await self.stop_session()

        self.detector.reset()
        self.context.configure(payload.context_window_size)
        self.context.reset()

        factory = get_session_factory()
        async with factory() as db:
            cfg = await self.settings_service.get_or_create(db)
            api_key, _ = self.settings_service.resolve_gemini_api_key(cfg)
            prof_row = await self.profile_service.get_or_create(db)
            prof_schema = self.profile_service.to_schema(prof_row)
            profile_in = CandidateProfileIn(**prof_schema.model_dump(exclude={"updated_at"}))

            if payload.store_transcripts:
                row = InterviewSession(
                    title=payload.title,
                    interview_type=payload.interview_type.value,
                    target_role=payload.target_role,
                    job_description=payload.job_description,
                    display_mode=payload.display_mode.value,
                    answer_length=payload.answer_length.value,
                    tone=payload.tone.value,
                    context_window_size=payload.context_window_size,
                    is_mock_interview=payload.is_mock_interview,
                    ai_answers_enabled=payload.ai_answers_enabled,
                    user_consent_granted=payload.user_consent_granted,
                    store_transcripts=True,
                )
                db.add(row)
                await db.commit()
                await db.refresh(row)
                session_id = row.id
            else:
                session_id = f"ephemeral-iv-{uuid.uuid4().hex[:10]}"

            await self.settings_service.log_consent(
                db,
                event_type="interview_start",
                scope="interview_assistant",
                granted=payload.user_consent_granted,
                details=f"type={payload.interview_type.value};mock={payload.is_mock_interview};store={payload.store_transcripts}",
            )

        self.runtime = InterviewRuntime(
            active=True,
            detection_paused=False,
            session_id=session_id,
            title=payload.title,
            interview_type=payload.interview_type.value,
            target_role=payload.target_role,
            job_description=payload.job_description,
            display_mode=payload.display_mode.value,
            answer_length=payload.answer_length.value,
            tone=payload.tone.value,
            context_window_size=payload.context_window_size,
            is_mock_interview=payload.is_mock_interview,
            ai_answers_enabled=payload.ai_answers_enabled,
            store_transcripts=payload.store_transcripts,
            started_monotonic=time.monotonic(),
            profile_snapshot=profile_in,
            api_key=api_key,
            text_model=cfg.text_model,
        )

        # Start receive-only audio capture & streaming speech transcription
        audio_cfg = AudioConfig(
            input_sample_rate=self.settings.audio_input_sample_rate,
            output_sample_rate=self.settings.audio_output_sample_rate,
            chunk_ms=self.settings.audio_chunk_ms,
            enable_noise_suppression=cfg.noise_suppression_enabled,
            enable_agc=cfg.agc_enabled,
        )
        self.transcription_service.start(api_key=api_key, model=cfg.live_model)
        try:
            if payload.is_mock_interview:
                self.audio_service.start_mock_mic(
                    mic_device_id=cfg.physical_mic_id,
                    config=audio_cfg,
                )
            else:
                self.audio_service.start_loopback(
                    loopback_device_id=cfg.loopback_input_id,
                    config=audio_cfg,
                )
        except Exception as exc:
            logger.warning(
                "Interview audio capture unavailable; manual mode still active", error=str(exc)
            )

        state = self.get_state()
        await self.broadcast({"type": "interview_state", "data": state.model_dump()})
        return state

    async def stop_session(self) -> InterviewLiveStateOut:
        await self.cancel_generation()
        self.audio_service.stop()
        await self.transcription_service.stop()

        if (
            self.runtime.active
            and self.runtime.store_transcripts
            and self.runtime.session_id
            and not self.runtime.session_id.startswith("ephemeral-")
        ):
            duration = int(max(0.0, time.monotonic() - self.runtime.started_monotonic))
            factory = get_session_factory()
            async with factory() as db:
                row = await db.get(InterviewSession, self.runtime.session_id)
                if row:
                    row.status = "completed"
                    row.ended_at = datetime.now(UTC)
                    row.duration_seconds = duration
                    await db.commit()

        self.runtime = InterviewRuntime()
        state = self.get_state()
        await self.broadcast({"type": "interview_state", "data": state.model_dump()})
        return state

    async def pause_detection(self) -> InterviewLiveStateOut:
        self.runtime.detection_paused = True
        self.audio_service.set_paused(True)
        state = self.get_state()
        await self.broadcast({"type": "interview_state", "data": state.model_dump()})
        return state

    async def resume_detection(self) -> InterviewLiveStateOut:
        self.runtime.detection_paused = False
        self.audio_service.set_paused(False)
        state = self.get_state()
        await self.broadcast({"type": "interview_state", "data": state.model_dump()})
        return state

    async def update_controls(self, payload: InterviewControlsRequest) -> InterviewLiveStateOut:
        if payload.display_mode is not None:
            self.runtime.display_mode = payload.display_mode.value
        if payload.answer_length is not None:
            self.runtime.answer_length = payload.answer_length.value
        if payload.tone is not None:
            self.runtime.tone = payload.tone.value
        if payload.detection_paused is not None:
            self.runtime.detection_paused = payload.detection_paused
            self.audio_service.set_paused(payload.detection_paused)
        if payload.ai_answers_enabled is not None:
            self.runtime.ai_answers_enabled = payload.ai_answers_enabled
            if not payload.ai_answers_enabled:
                await self.cancel_generation()
        if payload.context_window_size is not None:
            self.runtime.context_window_size = payload.context_window_size
            self.context.configure(payload.context_window_size)
        state = self.get_state()
        await self.broadcast({"type": "interview_state", "data": state.model_dump()})
        return state

    async def cancel_generation(self) -> None:
        """Cancel any outdated in-flight answer stream immediately."""
        if self._generation_task and not self._generation_task.done():
            self._generation_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._generation_task
        self._generation_task = None
        self.runtime.generating = False

    async def submit_manual_question(self, question: str) -> dict[str, Any]:
        """Allow manual question entry whether or not live audio capture is running."""
        cleaned = question.strip()
        if not self.runtime.active:
            # Refresh API key & profile for ad-hoc manual coaching
            factory = get_session_factory()
            async with factory() as db:
                cfg = await self.settings_service.get_or_create(db)
                api_key, _ = self.settings_service.resolve_gemini_api_key(cfg)
                prof = self.profile_service.to_schema(await self.profile_service.get_or_create(db))
                self.runtime.api_key = api_key
                self.runtime.text_model = cfg.text_model
                self.runtime.profile_snapshot = CandidateProfileIn(
                    **prof.model_dump(exclude={"updated_at"})
                )
        return await self._trigger_question_pipeline(cleaned, is_follow_up=False)

    def _on_audio_chunk(self, pcm_bytes: bytes, _level: AudioLevel) -> None:
        if not self.runtime.active or self.runtime.detection_paused:
            return
        self.transcription_service.enqueue_pcm16k(pcm_bytes)

    async def _on_transcription_status(self, status: str, message: str) -> None:
        await self.broadcast(
            {
                "type": "service_status",
                "data": {
                    "component": "interview_transcription",
                    "status": status,
                    "message": message,
                },
            }
        )

    async def _on_transcript_chunk(self, text: str, is_final: bool) -> None:
        if not self.runtime.active or self.runtime.detection_paused:
            return
        self.runtime.live_transcript = text
        await self.broadcast(
            {
                "type": "interview_transcript",
                "data": {"text": text, "is_final": is_final},
            }
        )
        detected = self.detector.ingest_transcript(text, is_final=is_final)
        if detected is not None:
            await self._trigger_question_pipeline(detected.text, is_follow_up=detected.is_follow_up)

    async def _trigger_question_pipeline(
        self, question: str, *, is_follow_up: bool
    ) -> dict[str, Any]:
        # Cancel outdated answer generation immediately when a new question arrives
        await self.cancel_generation()
        self.runtime.turns_count += 1
        turn_id = str(uuid.uuid4())
        turn_payload: dict[str, Any] = {
            "id": turn_id,
            "turn_index": self.runtime.turns_count,
            "question_text": question,
            "question_bengali": "",
            "answer_english": "",
            "answer_bengali": "",
            "technical_explanation": "",
            "keywords": [],
            "follow_ups": [],
            "star_breakdown": {},
            "consistency_warnings": [],
            "is_follow_up": is_follow_up,
            "latency_ms": 0.0,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.runtime.current_turn = turn_payload
        await self.broadcast({"type": "interview_question", "data": turn_payload})

        if not self.runtime.ai_answers_enabled:
            return turn_payload

        self.runtime.generating = True
        await self.broadcast({"type": "interview_state", "data": self.get_state().model_dump()})
        self._generation_task = asyncio.create_task(
            self._stream_and_finalize(turn_payload),
            name=f"interview-answer-{turn_id[:8]}",
        )
        return turn_payload

    async def _stream_and_finalize(self, turn_payload: dict[str, Any]) -> None:
        start = time.monotonic()
        question = str(turn_payload["question_text"])
        accumulated: list[str] = []
        first_chunk_ms: float | None = None

        try:
            if not self.runtime.api_key:
                await self.broadcast(
                    {
                        "type": "interview_error",
                        "data": {
                            "turn_id": turn_payload["id"],
                            "message": "Gemini API key is not configured. Add it in API & Usage to generate answers.",
                        },
                    }
                )
                return

            async for chunk in self.answer_service.stream_answer(
                api_key=self.runtime.api_key,
                model=self.runtime.text_model,
                interview_type=self.runtime.interview_type,
                target_role=self.runtime.target_role,
                job_description=self.runtime.job_description,
                display_mode=self.runtime.display_mode,
                answer_length=self.runtime.answer_length,
                tone=self.runtime.tone,
                profile=self.runtime.profile_snapshot,
                context_summary=self.context.build_context_summary(),
                question=question,
            ):
                if first_chunk_ms is None:
                    first_chunk_ms = (time.monotonic() - start) * 1000.0
                    self.runtime.latency_ms = first_chunk_ms
                accumulated.append(chunk)
                turn_payload["answer_english"] = "".join(accumulated)
                await self.broadcast(
                    {
                        "type": "interview_answer_chunk",
                        "data": {
                            "turn_id": turn_payload["id"],
                            "chunk": chunk,
                            "full_text": turn_payload["answer_english"],
                            "latency_ms": round(first_chunk_ms, 1),
                        },
                    }
                )

            full_answer = "".join(accumulated).strip()
            turn_payload["answer_english"] = full_answer
            turn_payload["latency_ms"] = round(
                (
                    first_chunk_ms
                    if first_chunk_ms is not None
                    else (time.monotonic() - start) * 1000.0
                ),
                1,
            )

            # Consistency check against candidate profile
            warnings = self.context.check_profile_consistency(
                question, full_answer, self.runtime.profile_snapshot
            )
            turn_payload["consistency_warnings"] = warnings

            # Update conversation memory window
            self.context.add_turn(
                question, full_answer, is_follow_up=bool(turn_payload["is_follow_up"])
            )

            # Extract Bengali meaning, explanation, keywords, follow-ups, STAR fields
            meta = await self.answer_service.extract_metadata(
                api_key=self.runtime.api_key,
                question=question,
                answer_english=full_answer,
                display_mode=self.runtime.display_mode,
                model=self.runtime.text_model,
            )
            turn_payload.update(meta)
            self.runtime.current_turn = turn_payload

            await self.broadcast({"type": "interview_answer_meta", "data": turn_payload})
            await self.broadcast({"type": "interview_answer_done", "data": turn_payload})

            if (
                self.runtime.store_transcripts
                and self.runtime.session_id
                and not self.runtime.session_id.startswith("ephemeral-")
            ):
                factory = get_session_factory()
                async with factory() as db:
                    db.add(
                        InterviewTurn(
                            id=str(turn_payload["id"]),
                            session_id=self.runtime.session_id,
                            turn_index=int(turn_payload["turn_index"]),
                            question_text=question,
                            question_bengali=str(turn_payload.get("question_bengali", "")),
                            answer_english=full_answer,
                            answer_bengali=str(turn_payload.get("answer_bengali", "")),
                            technical_explanation=str(
                                turn_payload.get("technical_explanation", "")
                            ),
                            keywords_json=json.dumps(turn_payload.get("keywords", [])),
                            follow_ups_json=json.dumps(turn_payload.get("follow_ups", [])),
                            star_breakdown_json=json.dumps(turn_payload.get("star_breakdown", {})),
                            consistency_warnings_json=json.dumps(warnings),
                            latency_ms=float(turn_payload["latency_ms"]),
                            is_follow_up=bool(turn_payload["is_follow_up"]),
                        )
                    )
                    await db.commit()
        except asyncio.CancelledError:
            await self.broadcast(
                {"type": "interview_answer_cancelled", "data": {"turn_id": turn_payload["id"]}}
            )
            raise
        except Exception as exc:
            logger.warning("Interview answer streaming failed", error=str(exc))
            await self.broadcast(
                {
                    "type": "interview_error",
                    "data": {"turn_id": turn_payload["id"], "message": str(exc)},
                }
            )
        finally:
            self.runtime.generating = False
            await self.broadcast({"type": "interview_state", "data": self.get_state().model_dump()})

    async def list_sessions(self) -> list[InterviewSessionOut]:
        factory = get_session_factory()
        async with factory() as db:
            rows = list(
                (
                    await db.execute(
                        select(InterviewSession)
                        .order_by(InterviewSession.started_at.desc())
                        .limit(50)
                    )
                )
                .scalars()
                .all()
            )
            return [session_to_out(r) for r in rows]

    async def get_session_detail(self, session_id: str) -> InterviewSessionDetailOut:
        factory = get_session_factory()
        async with factory() as db:
            row = await db.get(InterviewSession, session_id)
            if not row:
                raise NotFoundError("Interview session not found")
            turns = list(
                (
                    await db.execute(
                        select(InterviewTurn)
                        .where(InterviewTurn.session_id == session_id)
                        .order_by(InterviewTurn.turn_index.asc())
                    )
                )
                .scalars()
                .all()
            )
            return InterviewSessionDetailOut(
                **session_to_out(row).model_dump(),
                turns=[turn_to_out(t) for t in turns],
            )

    async def delete_session(self, session_id: str) -> None:
        factory = get_session_factory()
        async with factory() as db:
            row = await db.get(InterviewSession, session_id)
            if not row:
                raise NotFoundError("Interview session not found")
            await db.delete(row)
            await db.commit()

    async def delete_all_sessions(self) -> None:
        factory = get_session_factory()
        async with factory() as db:
            await db.execute(delete(InterviewTurn))
            await db.execute(delete(InterviewSession))
            await db.commit()
