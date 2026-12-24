"""Gemini Live API real-time bidirectional session manager.

Uses the official ``google-genai`` Python SDK pinned to ``v1beta`` for Live API
WebSocket streaming, with:
- Separate isolated sessions for Outgoing (BN -> EN) and Incoming (EN -> BN)
- Native 16kHz PCM16 input and 24kHz PCM16 output
- ``input_audio_transcription`` and ``output_audio_transcription``
- ``context_window_compression`` for long meetings
- ``session_resumption`` + ``go_away`` graceful reconnect handling
- Exponential backoff retry & usage metadata callbacks
- Zero exposure of GEMINI_API_KEY outside the backend
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import Settings
from app.core.logging import get_logger
from app.services.error_recovery import BackoffPolicy, ErrorRecoveryService

from .prompts import build_bn_to_en_instruction, build_en_to_bn_instruction
from .voices import normalize_voice_name

logger = get_logger("linguabridge.gemini.live")

Direction = Literal["outgoing", "incoming"]

AudioOutCallback = Callable[[Direction, bytes], Awaitable[None]]
TranscriptCallback = Callable[[Direction, str, str, bool, float], Awaitable[None]]
UsageCallback = Callable[[Direction, str, int, int], Awaitable[None]]
StatusCallback = Callable[[Direction, str, str], Awaitable[None]]


@dataclass
class LiveSessionOptions:
    model: str
    voice_name: str
    tone: str = "professional"
    response_audio: bool = True
    improve_grammar: bool = True
    mix_language: bool = True
    glossary: Sequence[dict[str, object]] | None = None


class _SingleLiveStream:
    """Manages one resilient Gemini Live API connection (outgoing OR incoming)."""

    def __init__(
        self,
        direction: Direction,
        api_key: str,
        settings: Settings,
        options: LiveSessionOptions,
        recovery: ErrorRecoveryService,
        on_audio: AudioOutCallback,
        on_transcript: TranscriptCallback,
        on_usage: UsageCallback,
        on_status: StatusCallback,
    ) -> None:
        self.direction = direction
        self.api_key = api_key
        self.settings = settings
        self.options = options
        self.recovery = recovery
        self.on_audio = on_audio
        self.on_transcript = on_transcript
        self.on_usage = on_usage
        self.on_status = on_status

        self._stop_event = asyncio.Event()
        self._audio_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=120)
        self._task: asyncio.Task[None] | None = None
        self._resumption_handle: str | None = None
        self._session: Any = None
        self._input_transcript_buf: list[str] = []
        self._output_transcript_buf: list[str] = []
        self._turn_start_ts: float | None = None
        self._status: str = "idle"
        self.reconnect_count: int = 0
        self.component_name = f"gemini_{direction}"

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def status(self) -> str:
        return self._status

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._lifecycle_loop(), name=f"gemini-live-{self.direction}"
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self._session = None
        await self._emit_status("idle", "Stopped")

    def enqueue_pcm16k(self, pcm_bytes: bytes) -> None:
        """Non-blocking drop-oldest push to keep latency low."""
        if not pcm_bytes or self._stop_event.is_set():
            return
        if self._audio_queue.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                self._audio_queue.get_nowait()
        with contextlib.suppress(asyncio.QueueFull):
            self._audio_queue.put_nowait(pcm_bytes)

    async def send_text_turn(self, text: str) -> None:
        """Send an explicit text utterance (used for TTS/manual preview delivery)."""
        if self._session is None or not text.strip():
            return
        try:
            await self._session.send_realtime_input(text=text.strip())
        except Exception as exc:
            logger.warning("Failed sending text turn", direction=self.direction, error=str(exc))

    async def _emit_status(self, status: str, message: str, *, error: str | None = None) -> None:
        self._status = status
        self.recovery.mark_status(self.component_name, status, message, error=error)
        await self.on_status(self.direction, status, message)

    def _build_config(self, types_mod: Any) -> Any:
        instruction = (
            build_bn_to_en_instruction(
                tone=self.options.tone,
                improve_grammar=self.options.improve_grammar,
                mix_language=self.options.mix_language,
                glossary=self.options.glossary,
            )
            if self.direction == "outgoing"
            else build_en_to_bn_instruction(
                tone=self.options.tone,
                glossary=self.options.glossary,
            )
        )
        modalities = ["AUDIO"] if self.options.response_audio else ["TEXT"]
        voice = normalize_voice_name(self.options.voice_name, self.settings.gemini_default_voice)

        cfg_kwargs: dict[str, Any] = {
            "response_modalities": modalities,
            "system_instruction": types_mod.Content(parts=[types_mod.Part(text=instruction)]),
            "input_audio_transcription": types_mod.AudioTranscriptionConfig(),
            "output_audio_transcription": types_mod.AudioTranscriptionConfig(),
        }
        if self.options.response_audio:
            cfg_kwargs["speech_config"] = types_mod.SpeechConfig(
                voice_config=types_mod.VoiceConfig(
                    prebuilt_voice_config=types_mod.PrebuiltVoiceConfig(voice_name=voice)
                )
            )
        if hasattr(types_mod, "ContextWindowCompressionConfig") and hasattr(
            types_mod, "SlidingWindow"
        ):
            cfg_kwargs["context_window_compression"] = types_mod.ContextWindowCompressionConfig(
                trigger_tokens=self.settings.gemini_context_trigger_tokens,
                sliding_window=types_mod.SlidingWindow(
                    target_tokens=self.settings.gemini_context_target_tokens
                ),
            )
        if hasattr(types_mod, "SessionResumptionConfig"):
            cfg_kwargs["session_resumption"] = types_mod.SessionResumptionConfig(
                handle=self._resumption_handle
            )
        return types_mod.LiveConnectConfig(**cfg_kwargs)

    async def _lifecycle_loop(self) -> None:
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
            await self._emit_status("error", "google-genai SDK not installed", error=str(exc))
            return

        client = genai.Client(
            api_key=self.api_key,
            http_options={"api_version": self.settings.gemini_api_version},
        )

        while not self._stop_event.is_set():
            try:
                await self._emit_status("degraded", f"Connecting to {self.options.model}...")
                config = self._build_config(genai_types)
                async with client.aio.live.connect(
                    model=self.options.model, config=config
                ) as session:
                    self._session = session
                    attempt = 0
                    await self._emit_status("healthy", f"Connected ({self.options.model})")

                    sender = asyncio.create_task(self._send_loop(session, genai_types))
                    receiver = asyncio.create_task(self._receive_loop(session))
                    done, pending = await asyncio.wait(
                        {sender, receiver},
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    for task in pending:
                        task.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await task
                    for task in done:
                        task_exc = task.exception()
                        if task_exc and not isinstance(task_exc, asyncio.CancelledError):
                            raise task_exc
                self._session = None
                if not self._stop_event.is_set():
                    self.reconnect_count += 1
                    logger.info("Rotating Gemini Live session", direction=self.direction)
                    await asyncio.sleep(0.25)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._session = None
                attempt += 1
                if attempt > backoff.max_retries:
                    await self._emit_status(
                        "error",
                        "Gemini Live connection failed after max retries. Use text fallback or reconnect.",
                        error=str(exc),
                    )
                    break
                delay = backoff.delay_for_attempt(attempt - 1)
                await self._emit_status(
                    "degraded",
                    f"Reconnecting in {delay:.1f}s (attempt {attempt}/{backoff.max_retries})",
                    error=str(exc),
                )
                logger.warning(
                    "Gemini Live session error; backing off",
                    direction=self.direction,
                    attempt=attempt,
                    delay_sec=round(delay, 2),
                    error=str(exc),
                )
                await asyncio.sleep(delay)

    async def _send_loop(self, session: Any, types_mod: Any) -> None:
        while not self._stop_event.is_set():
            pcm = await self._audio_queue.get()
            if self._turn_start_ts is None:
                self._turn_start_ts = time.monotonic()
            await session.send_realtime_input(
                audio=types_mod.Blob(data=pcm, mime_type="audio/pcm;rate=16000")
            )

    async def _receive_loop(self, session: Any) -> None:
        async for response in session.receive():
            if self._stop_event.is_set():
                break

            # Session resumption token update
            resumption = getattr(response, "session_resumption_update", None)
            if resumption is not None:
                new_handle = getattr(resumption, "new_handle", None)
                if new_handle:
                    self._resumption_handle = str(new_handle)

            # GoAway warning before server rotates connection
            go_away = getattr(response, "go_away", None)
            if go_away is not None:
                logger.info(
                    "Received Gemini GoAway; rotating session smoothly",
                    direction=self.direction,
                )
                await self._emit_status("degraded", "Rotating live session gracefully...")
                return

            # Usage metadata
            usage = getattr(response, "usage_metadata", None)
            if usage is not None:
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "response_token_count", 0) or 0)
                if in_tok or out_tok:
                    await self.on_usage(self.direction, self.options.model, in_tok, out_tok)

            sc = getattr(response, "server_content", None)
            if sc is None:
                continue

            in_tx = getattr(sc, "input_transcription", None)
            if in_tx and getattr(in_tx, "text", None):
                self._input_transcript_buf.append(str(in_tx.text))

            out_tx = getattr(sc, "output_transcription", None)
            if out_tx and getattr(out_tx, "text", None):
                self._output_transcript_buf.append(str(out_tx.text))

            model_turn = getattr(sc, "model_turn", None)
            if model_turn and getattr(model_turn, "parts", None):
                for part in model_turn.parts:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        raw = inline.data
                        if isinstance(raw, (bytes, bytearray)):
                            await self.on_audio(self.direction, bytes(raw))
                    txt = getattr(part, "text", None)
                    if txt and not self.options.response_audio:
                        self._output_transcript_buf.append(str(txt))

            turn_complete = bool(getattr(sc, "turn_complete", False))
            if self._output_transcript_buf or (turn_complete and self._input_transcript_buf):
                src_text = " ".join(self._input_transcript_buf).strip()
                tgt_text = " ".join(self._output_transcript_buf).strip()
                latency_ms = 0.0
                if self._turn_start_ts is not None:
                    latency_ms = (time.monotonic() - self._turn_start_ts) * 1000.0
                if tgt_text or src_text:
                    await self.on_transcript(
                        self.direction,
                        src_text,
                        tgt_text,
                        turn_complete,
                        round(latency_ms, 1),
                    )
                if turn_complete:
                    self._input_transcript_buf.clear()
                    self._output_transcript_buf.clear()
                    self._turn_start_ts = None


class GeminiLiveSessionManager:
    """Coordinates isolated outgoing (BN->EN) and incoming (EN->BN) live sessions."""

    def __init__(
        self,
        settings: Settings,
        recovery: ErrorRecoveryService,
        on_audio: AudioOutCallback,
        on_transcript: TranscriptCallback,
        on_usage: UsageCallback,
        on_status: StatusCallback,
    ) -> None:
        self.settings = settings
        self.recovery = recovery
        self.on_audio = on_audio
        self.on_transcript = on_transcript
        self.on_usage = on_usage
        self.on_status = on_status
        self._outgoing: _SingleLiveStream | None = None
        self._incoming: _SingleLiveStream | None = None

    async def start(
        self,
        *,
        api_key: str,
        enable_outgoing: bool,
        enable_incoming: bool,
        outgoing_options: LiveSessionOptions,
        incoming_options: LiveSessionOptions,
    ) -> None:
        await self.stop()
        if not api_key:
            await self.on_status(
                "outgoing", "degraded", "API key missing — configure in API & Usage"
            )
            await self.on_status(
                "incoming", "degraded", "API key missing — configure in API & Usage"
            )
            return
        if enable_outgoing:
            self._outgoing = _SingleLiveStream(
                direction="outgoing",
                api_key=api_key,
                settings=self.settings,
                options=outgoing_options,
                recovery=self.recovery,
                on_audio=self.on_audio,
                on_transcript=self.on_transcript,
                on_usage=self.on_usage,
                on_status=self.on_status,
            )
            self._outgoing.start()
        if enable_incoming:
            self._incoming = _SingleLiveStream(
                direction="incoming",
                api_key=api_key,
                settings=self.settings,
                options=incoming_options,
                recovery=self.recovery,
                on_audio=self.on_audio,
                on_transcript=self.on_transcript,
                on_usage=self.on_usage,
                on_status=self.on_status,
            )
            self._incoming.start()

    async def stop(self) -> None:
        tasks = []
        if self._outgoing:
            tasks.append(self._outgoing.stop())
        if self._incoming:
            tasks.append(self._incoming.stop())
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._outgoing = None
        self._incoming = None

    def push_outgoing_pcm(self, pcm_bytes: bytes) -> None:
        if self._outgoing:
            self._outgoing.enqueue_pcm16k(pcm_bytes)

    def push_incoming_pcm(self, pcm_bytes: bytes) -> None:
        if self._incoming:
            self._incoming.enqueue_pcm16k(pcm_bytes)

    async def send_outgoing_text(self, text: str) -> None:
        if self._outgoing:
            await self._outgoing.send_text_turn(text)

    @property
    def overall_status(self) -> str:
        statuses = [s.status for s in (self._outgoing, self._incoming) if s is not None]
        if not statuses:
            return "idle"
        if all(s == "healthy" for s in statuses):
            return "healthy"
        if any(s == "error" for s in statuses):
            return "error"
        return "degraded"
