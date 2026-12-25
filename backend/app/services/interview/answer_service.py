"""Streaming Gemini answer generation, transforms, and mock interview AI service."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator
from typing import Any

from app.core.config import Settings
from app.core.exceptions import GeminiNotConfiguredError
from app.core.logging import get_logger
from app.schemas.interview import CandidateProfileIn

from .profile_service import CandidateProfileService
from .prompts import (
    build_metadata_prompt,
    build_mock_evaluate_prompt,
    build_mock_question_prompt,
    build_mock_summary_prompt,
    build_streaming_answer_prompt,
    build_transform_prompt,
)

logger = get_logger("linguabridge.interview.answer")


def _parse_json_safe(raw: str, fallback: dict[str, Any]) -> dict[str, Any]:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else fallback
    except json.JSONDecodeError:
        return fallback


class InterviewAnswerService:
    """Streams interview answers and runs structured metadata/transform/mock evaluations."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def stream_answer(
        self,
        *,
        api_key: str,
        model: str | None = None,
        interview_type: str,
        target_role: str,
        job_description: str,
        display_mode: str,
        answer_length: str,
        tone: str,
        profile: CandidateProfileIn,
        context_summary: str,
        question: str,
        consistency_warnings: list[str] | None = None,
    ) -> AsyncGenerator[str, None]:
        """Yield spoken English answer chunks progressively as Gemini streams them."""
        if not api_key:
            raise GeminiNotConfiguredError()

        from google import genai
        from google.genai import types

        profile_summary = CandidateProfileService.build_minimal_prompt_summary(profile)
        sys_prompt, user_prompt = build_streaming_answer_prompt(
            interview_type=interview_type,
            target_role=target_role,
            job_description=job_description,
            display_mode=display_mode,
            answer_length=answer_length,
            tone=tone,
            profile_summary=profile_summary,
            context_summary=context_summary,
            question=question,
            consistency_warnings=consistency_warnings,
        )
        active_model = model or self.settings.gemini_text_model
        client = genai.Client(api_key=api_key)
        stream = await client.aio.models.generate_content_stream(
            model=active_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=sys_prompt,
                temperature=0.3,
            ),
        )
        async for chunk in stream:
            text = getattr(chunk, "text", None)
            if text:
                yield str(text)

    async def extract_metadata(
        self,
        *,
        api_key: str,
        question: str,
        answer_english: str,
        display_mode: str,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Generate Bengali question translation, BN answer explanation, keywords, follow-ups & STAR."""
        default: dict[str, Any] = {
            "question_bengali": "",
            "answer_bengali": "",
            "technical_explanation": "",
            "keywords": [],
            "follow_ups": [],
            "star_breakdown": {},
        }
        if not api_key:
            return default
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            resp = await client.aio.models.generate_content(
                model=model or self.settings.gemini_text_model,
                contents=build_metadata_prompt(
                    question=question,
                    answer_english=answer_english,
                    display_mode=display_mode,
                    include_bn_explanation=(display_mode != "quick"),
                ),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.15,
                ),
            )
            parsed = _parse_json_safe(resp.text or "{}", default)
            return {
                "question_bengali": str(parsed.get("question_bengali", "")),
                "answer_bengali": str(parsed.get("answer_bengali", "")),
                "technical_explanation": str(parsed.get("technical_explanation", "")),
                "keywords": [str(x) for x in parsed.get("keywords", [])][:8],
                "follow_ups": [str(x) for x in parsed.get("follow_ups", [])][:3],
                "star_breakdown": (
                    {str(k): str(v) for k, v in parsed.get("star_breakdown", {}).items()}
                    if isinstance(parsed.get("star_breakdown"), dict)
                    else {}
                ),
            }
        except Exception as exc:
            logger.warning("Failed extracting interview metadata", error=str(exc))
            return default

    async def transform_answer(
        self,
        *,
        api_key: str,
        action: str,
        question: str,
        current_answer: str,
        tone: str,
        profile: CandidateProfileIn,
        model: str | None = None,
    ) -> dict[str, Any]:
        if not api_key:
            raise GeminiNotConfiguredError()
        from google import genai
        from google.genai import types

        profile_summary = CandidateProfileService.build_minimal_prompt_summary(profile)
        sys_prompt, user_prompt = build_transform_prompt(
            action=action,
            question=question,
            current_answer=current_answer,
            tone=tone,
            profile_summary=profile_summary,
        )
        start = time.monotonic()
        client = genai.Client(api_key=api_key)
        resp = await client.aio.models.generate_content(
            model=model or self.settings.gemini_text_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=sys_prompt,
                temperature=0.3,
            ),
        )
        return {
            "action": action,
            "result": (resp.text or "").strip(),
            "latency_ms": round((time.monotonic() - start) * 1000.0, 1),
        }

    async def generate_mock_question(
        self,
        *,
        api_key: str,
        interview_type: str,
        target_role: str,
        job_description: str,
        difficulty: str,
        previous_questions: list[str],
        profile: CandidateProfileIn,
        model: str | None = None,
    ) -> dict[str, Any]:
        if not api_key:
            raise GeminiNotConfiguredError()
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resp = await client.aio.models.generate_content(
            model=model or self.settings.gemini_text_model,
            contents=build_mock_question_prompt(
                interview_type=interview_type,
                target_role=target_role,
                job_description=job_description,
                difficulty=difficulty,
                previous_questions=previous_questions,
                profile_summary=CandidateProfileService.build_minimal_prompt_summary(profile),
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.5,
            ),
        )
        parsed = _parse_json_safe(
            resp.text or "{}",
            {"question": "Tell me about a technical challenge you solved recently."},
        )
        return {
            "question": str(parsed.get("question", "")),
            "question_bengali": str(parsed.get("question_bengali", "")),
            "topic": str(parsed.get("topic", interview_type)),
            "is_follow_up": bool(parsed.get("is_follow_up", False)),
        }

    async def evaluate_mock_answer(
        self,
        *,
        api_key: str,
        question: str,
        candidate_answer: str,
        interview_type: str,
        target_role: str,
        profile: CandidateProfileIn,
        model: str | None = None,
    ) -> dict[str, Any]:
        if not api_key:
            raise GeminiNotConfiguredError()
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resp = await client.aio.models.generate_content(
            model=model or self.settings.gemini_text_model,
            contents=build_mock_evaluate_prompt(
                question=question,
                candidate_answer=candidate_answer,
                interview_type=interview_type,
                target_role=target_role,
                profile_summary=CandidateProfileService.build_minimal_prompt_summary(profile),
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.25,
            ),
        )
        parsed = _parse_json_safe(resp.text or "{}", {})
        return {
            "score": int(parsed.get("score", 7) or 7),
            "grammar_feedback": str(parsed.get("grammar_feedback", "")),
            "technical_accuracy": str(parsed.get("technical_accuracy", "")),
            "better_answer_english": str(parsed.get("better_answer_english", "")),
            "feedback_bengali": str(parsed.get("feedback_bengali", "")),
            "follow_up_question": str(parsed.get("follow_up_question", "")),
        }

    async def generate_mock_summary(
        self,
        *,
        api_key: str,
        interview_type: str,
        target_role: str,
        qa_pairs: list[dict[str, str]],
        model: str | None = None,
    ) -> dict[str, Any]:
        if not api_key:
            raise GeminiNotConfiguredError()
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        resp = await client.aio.models.generate_content(
            model=model or self.settings.gemini_text_model,
            contents=build_mock_summary_prompt(
                interview_type=interview_type,
                target_role=target_role,
                qa_pairs=qa_pairs,
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        parsed = _parse_json_safe(resp.text or "{}", {})
        return {
            "overall_score": int(parsed.get("overall_score", 7) or 7),
            "summary": str(parsed.get("summary", "")),
            "summary_bengali": str(parsed.get("summary_bengali", "")),
            "strengths": [str(x) for x in parsed.get("strengths", [])],
            "areas_to_improve": [str(x) for x in parsed.get("areas_to_improve", [])],
            "recommended_next_steps": [str(x) for x in parsed.get("recommended_next_steps", [])],
        }
