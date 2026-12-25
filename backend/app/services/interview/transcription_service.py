"""Streaming speech recognition service powered by Gemini Live API (`v1beta`).

Uses `response_modalities=["TEXT"]` and `input_audio_transcription` ONLY so no
audio is ever generated or played into a meeting.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.config import Settings
from app.core.logging import get_logger
from app.services.error_recovery import BackoffPolicy, ErrorRecoveryService

logger = get_logger("linguabridge.interview.transcribe")

TranscriptChunkCallback = Callable[[str, bool], Awaitable[None]]
StatusChangeCallback = Callable[[str, str], Awaitable[None]]


class InterviewTranscriptionService:
    """Streams interviewer PCM16k audio to Gemini Live for real-time English STT."""

    def __init__(
        self,
        settings: Settings,
        recovery: ErrorRecoveryService,
        on_transcript: TranscriptChunkCallback,
        on_status: StatusChangeCallback,
    ) -> None:
        self.settings = settings
        self.recovery = recovery
        self.on_transcript = on_transcript
        self.on_status = on_status

        self._stop_event = asyncio.Event()
        self._audio_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=120)
        self._task: asyncio.Task[None] | None = None
        self._resumption_handle: str | None = None
        self.status: str = "idle"
        self.component_name = "interview_transcription"

    def start(self, *, api_key: str, model: str | None = None) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        chosen_model = model or self.settings.gemini_live_model
        self._task = asyncio.create_task(
            self._run_loop(api_key=api_key, model=chosen_model),
            name="interview-transcription",
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        await self._emit_status("idle", "Stopped")

    def enqueue_pcm16k(self, pcm_bytes: bytes) -> None:
        if not pcm_bytes or self._stop_event.is_set():
            return
        if self._audio_queue.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                self._audio_queue.get_nowait()
        with contextlib.suppress(asyncio.QueueFull):
            self._audio_queue.put_nowait(pcm_bytes)

    async def _emit_status(self, status: str, message: str, *, error: str | None = None) -> None:
        self.status = status
        self.recovery.mark_status(self.component_name, status, message, error=error)
        await self.on_status(status, message)

    async def _run_loop(self, *, api_key: str, model: str) -> None:
        if not api_key:
            await self._emit_status(
                "degraded",
                "Gemini API key not configured. Manual question entry remains available.",
            )
            return

        backoff = BackoffPolicy(
            base_delay_sec=self.settings.gemini_reconnect_base_delay_sec,
            max_delay_sec=self.settings.gemini_reconnect_max_delay_sec,
            max_retries=self.settings.gemini_session_max_retries,
        )
        attempt = 0

        try:
            from google import genai
            from google.genai import types as genai_types
        except Exception as exc:
            await self._emit_status("error", "google-genai SDK unavailable", error=str(exc))
            return

        client = genai.Client(
            api_key=api_key,
            http_options={"api_version": self.settings.gemini_api_version},
        )

        while not self._stop_event.is_set():
            try:
                await self._emit_status("degraded", f"Connecting transcription ({model})...")
                cfg_kwargs: dict[str, Any] = {
                    "response_modalities": ["TEXT"],
                    "input_audio_transcription": genai_types.AudioTranscriptionConfig(),
                    "system_instruction": genai_types.Content(
                        parts=[
                            genai_types.Part(
                                text=(
                                    "You are a silent real-time speech transcriber listening to an English interviewer. "
                                    "Do NOT answer questions and do NOT generate commentary; simply keep transcription active."
                                )
                            )
                        ]
                    ),
                }
                if hasattr(genai_types, "SessionResumptionConfig"):
                    cfg_kwargs["session_resumption"] = genai_types.SessionResumptionConfig(
                        handle=self._resumption_handle
                    )
                config = genai_types.LiveConnectConfig(**cfg_kwargs)

                async with client.aio.live.connect(model=model, config=config) as session:
                    attempt = 0
                    await self._emit_status("healthy", f"Listening ({model})")

                    sender = asyncio.create_task(self._send_loop(session, genai_types))
                    receiver = asyncio.create_task(self._receive_loop(session))
                    done, pending = await asyncio.wait(
                        {sender, receiver}, return_when=asyncio.FIRST_COMPLETED
                    )
                    for task in pending:
                        task.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await task
                    for task in done:
                        task_exc = task.exception()
                        if task_exc and not isinstance(task_exc, asyncio.CancelledError):
                            raise task_exc
                if not self._stop_event.is_set():
                    await asyncio.sleep(0.25)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                attempt += 1
                if attempt > backoff.max_retries:
                    await self._emit_status(
                        "error",
                        "Transcription disconnected after retries. Use manual question entry or restart.",
                        error=str(exc),
                    )
                    break
                delay = backoff.delay_for_attempt(attempt - 1)
                await self._emit_status(
                    "degraded",
                    f"Reconnecting transcription in {delay:.1f}s...",
                    error=str(exc),
                )
                await asyncio.sleep(delay)

    async def _send_loop(self, session: Any, types_mod: Any) -> None:
        while not self._stop_event.is_set():
            pcm = await self._audio_queue.get()
            await session.send_realtime_input(
                audio=types_mod.Blob(data=pcm, mime_type="audio/pcm;rate=16000")
            )

    async def _receive_loop(self, session: Any) -> None:
        buffered: list[str] = []
        async for response in session.receive():
            if self._stop_event.is_set():
                break

            resumption = getattr(response, "session_resumption_update", None)
            if resumption is not None:
                new_handle = getattr(resumption, "new_handle", None)
                if new_handle:
                    self._resumption_handle = str(new_handle)

            if getattr(response, "go_away", None) is not None:
                logger.info("Interview transcription received GoAway; rotating")
                return

            sc = getattr(response, "server_content", None)
            if sc is None:
                continue

            in_tx = getattr(sc, "input_transcription", None)
            if in_tx and getattr(in_tx, "text", None):
                chunk_text = str(in_tx.text).strip()
                if chunk_text:
                    buffered.append(chunk_text)
                    await self.on_transcript(chunk_text, False)

            if bool(getattr(sc, "turn_complete", False)) and buffered:
                full = " ".join(buffered).strip()
                buffered.clear()
                await self.on_transcript(full, True)
