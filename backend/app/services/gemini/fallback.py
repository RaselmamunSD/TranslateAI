"""Text-based Gemini translation fallback, connectivity check, and consent-gated summaries."""

from __future__ import annotations

import json
import time
from collections.abc import Sequence

from app.core.config import Settings
from app.core.exceptions import GeminiNotConfiguredError
from app.core.logging import get_logger

from .prompts import build_bn_to_en_instruction, build_en_to_bn_instruction

logger = get_logger("linguabridge.gemini.fallback")


class GeminiFallbackService:
    """Handles REST text translation fallback, connection tests, and meeting summaries."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def test_connection(self, api_key: str, model: str | None = None) -> dict[str, object]:
        active_model = model or self.settings.gemini_text_model
        if not api_key:
            return {
                "ok": False,
                "configured": False,
                "live_model": self.settings.gemini_live_model,
                "text_model": active_model,
                "latency_ms": 0.0,
                "message": "GEMINI_API_KEY is not configured yet. Add it in .env or on the API & Usage page.",
            }
        start = time.monotonic()
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            resp = await client.aio.models.generate_content(
                model=active_model,
                contents="Reply with OK only.",
            )
            elapsed = (time.monotonic() - start) * 1000.0
            return {
                "ok": bool(resp.text),
                "configured": True,
                "live_model": self.settings.gemini_live_model,
                "text_model": active_model,
                "latency_ms": round(elapsed, 1),
                "message": f"Connected successfully to {active_model} ({elapsed:.0f} ms).",
            }
        except Exception as exc:
            elapsed = (time.monotonic() - start) * 1000.0
            logger.warning("Gemini connectivity test failed", error=str(exc))
            return {
                "ok": False,
                "configured": True,
                "live_model": self.settings.gemini_live_model,
                "text_model": active_model,
                "latency_ms": round(elapsed, 1),
                "message": f"Connection failed: {exc}",
            }

    async def translate_text(
        self,
        *,
        api_key: str,
        text: str,
        source_language: str,
        target_language: str,
        tone: str = "professional",
        improve_grammar: bool = True,
        model: str | None = None,
        glossary: Sequence[dict[str, object]] | None = None,
    ) -> dict[str, object]:
        if not api_key:
            raise GeminiNotConfiguredError()
        active_model = model or self.settings.gemini_text_model
        is_bn_to_en = target_language.lower().startswith("en")
        system_prompt = (
            build_bn_to_en_instruction(
                tone=tone, improve_grammar=improve_grammar, glossary=glossary
            )
            if is_bn_to_en
            else build_en_to_bn_instruction(tone=tone, glossary=glossary)
        )
        start = time.monotonic()
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = await client.aio.models.generate_content(
            model=active_model,
            contents=f"Translate from {source_language} to {target_language}:\n\n{text}",
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        latency_ms = (time.monotonic() - start) * 1000.0
        translated = (response.text or "").strip()
        usage = getattr(response, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        return {
            "translated_text": translated,
            "model": active_model,
            "latency_ms": round(latency_ms, 1),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
        }

    async def generate_meeting_summary(
        self,
        *,
        api_key: str,
        transcript_lines: list[str],
        model: str | None = None,
    ) -> dict[str, object]:
        """Generate summary, action items, and technical terms ONLY after consent."""
        if not api_key:
            raise GeminiNotConfiguredError()
        if not transcript_lines:
            return {
                "summary": "No transcript lines available.",
                "action_items": [],
                "extracted_terms": [],
            }

        active_model = model or self.settings.gemini_text_model
        joined = "\n".join(transcript_lines[:200])
        prompt = (
            "Analyze the following bilingual meeting transcript and respond ONLY as valid JSON "
            'with keys: "summary" (concise paragraph), "action_items" (array of strings), '
            'and "extracted_terms" (array of technical terms mentioned).\n\n'
            f"TRANSCRIPT:\n{joined}"
        )
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        response = await client.aio.models.generate_content(
            model=active_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        raw = (response.text or "{}").strip()
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"summary": raw, "action_items": [], "extracted_terms": []}
        return {
            "summary": str(parsed.get("summary", "")),
            "action_items": [str(x) for x in parsed.get("action_items", [])][:20],
            "extracted_terms": [str(x) for x in parsed.get("extracted_terms", [])][:30],
        }
