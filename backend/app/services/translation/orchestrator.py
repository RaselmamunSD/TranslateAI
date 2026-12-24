"""Central real-time Translation Orchestrator.

Connects:
- AudioInputService (physical mic + WASAPI loopback)
- FeedbackLoopGuard (prevents self-translation & echo loops)
- GeminiLiveSessionManager (isolated BN->EN and EN->BN Live API streams)
- AudioOutputService (VB-CABLE virtual mic + private headphones)
- Safety Guardrails (sensitive info, commitments, numeric discrepancies)
- WebSocket broadcast manager + opt-in transcript persistence
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from linguabridge_audio import AudioConfig, AudioLevel, FeedbackLoopGuard
from sqlalchemy import select

from app.core.config import Settings
from app.core.exceptions import ConsentRequiredError
from app.core.logging import get_logger
from app.database.session import get_session_factory
from app.models import GlossaryTerm
from app.schemas import LiveSessionStateOut, MeetingStartRequest
from app.services.audio.device_manager import AudioDeviceManager
from app.services.audio.input_service import AudioInputService
from app.services.audio.output_service import AudioOutputService
from app.services.error_recovery import ErrorRecoveryService
from app.services.gemini.live_manager import GeminiLiveSessionManager, LiveSessionOptions
from app.services.meetings.session_manager import MeetingSessionService
from app.services.settings_service import SettingsService
from app.services.transcripts.service import TranscriptService
from app.services.translation.guardrails import analyze_translation_safety

logger = get_logger("linguabridge.orchestrator")

EventBroadcaster = Callable[[dict[str, Any]], Coroutine[Any, Any, None]]


@dataclass
class ActiveMeetingRuntime:
    meeting_id: str | None = None
    title: str = ""
    platform: str = "zoom"
    mode: str = "bidirectional"
    tone: str = "professional"
    vad_mode: str = "auto"
    started_monotonic: float = 0.0
    active: bool = False
    paused: bool = False
    mute_outgoing_tts: bool = False
    mute_incoming_tts: bool = False
    push_to_talk_active: bool = False
    auto_delivery_enabled: bool = True
    preview_sensitive_info: bool = True
    warn_uncertain_numbers: bool = True
    store_transcripts: bool = False
    pending_preview_text: str | None = None
    latency_samples: list[float] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    in_memory_transcripts: list[dict[str, object]] = field(default_factory=list)
    last_level_emit: float = 0.0


class TranslationOrchestrator:
    """Owns the live bidirectional meeting translation pipeline."""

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

        self.loop_guard = FeedbackLoopGuard()
        self.meeting_service = MeetingSessionService()
        self.transcript_service = TranscriptService()
        self.runtime = ActiveMeetingRuntime()

        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._same_loopback_endpoint = True
        self._echo_guard_enabled = True

        self.input_service = AudioInputService(
            backend=device_manager.backend,
            on_pcm=self._on_audio_capture_thread,
        )
        self.output_service = AudioOutputService(backend=device_manager.backend)
        self.gemini_manager = GeminiLiveSessionManager(
            settings=settings,
            recovery=recovery,
            on_audio=self._on_gemini_audio,
            on_transcript=self._on_gemini_transcript,
            on_usage=self._on_gemini_usage,
            on_status=self._on_gemini_status,
        )

    def get_state(self) -> LiveSessionStateOut:
        duration = 0
        if self.runtime.active and self.runtime.started_monotonic > 0:
            duration = int(time.monotonic() - self.runtime.started_monotonic)
        avg_lat = (
            round(
                sum(self.runtime.latency_samples[-20:]) / len(self.runtime.latency_samples[-20:]), 1
            )
            if self.runtime.latency_samples
            else 0.0
        )
        return LiveSessionStateOut(
            active=self.runtime.active,
            paused=self.runtime.paused,
            meeting_id=self.runtime.meeting_id,
            title=self.runtime.title or None,
            platform=self.runtime.platform,
            mode=self.runtime.mode,
            tone=self.runtime.tone,
            vad_mode=self.runtime.vad_mode,
            mute_outgoing_tts=self.runtime.mute_outgoing_tts,
            mute_incoming_tts=self.runtime.mute_incoming_tts,
            push_to_talk_active=self.runtime.push_to_talk_active,
            auto_delivery_enabled=self.runtime.auto_delivery_enabled,
            duration_seconds=duration,
            latency_ms=avg_lat,
            gemini_status=self.gemini_manager.overall_status,
            audio_status="active" if self.input_service.is_running else "idle",
            pending_preview_text=self.runtime.pending_preview_text,
            isolation_stats=self.loop_guard.stats,
        )

    async def start_meeting(self, req: MeetingStartRequest) -> LiveSessionStateOut:
        if self.settings.privacy_require_consent and not req.user_consent_granted:
            raise ConsentRequiredError(
                "Please confirm microphone and AI audio processing consent before starting translation."
            )

        if self.runtime.active:
            await self.stop_meeting()

        self._event_loop = asyncio.get_running_loop()
        session_factory = get_session_factory()
        async with session_factory() as db:
            cfg = await self.settings_service.get_or_create(db)
            api_key, _source = self.settings_service.resolve_gemini_api_key(cfg)
            glossary_rows = list((await db.execute(select(GlossaryTerm))).scalars().all())
            glossary_payload = [
                {
                    "term": g.term,
                    "preferred_translation": g.preferred_translation,
                    "preserve_exact": g.preserve_exact,
                }
                for g in glossary_rows
            ]

            meeting_id: str | None = None
            if req.store_transcripts or cfg.store_transcripts_by_default:
                row = await self.meeting_service.create(
                    db,
                    title=req.title,
                    platform=req.platform,
                    mode=req.mode.value,
                    tone=req.tone.value,
                    user_consent_granted=req.user_consent_granted,
                    client_consent_confirmed=req.client_consent_confirmed,
                    transcript_storage_enabled=True,
                )
                meeting_id = row.id
            else:
                # Ephemeral session ID — nothing persisted to DB by default
                meeting_id = f"ephemeral-{uuid.uuid4().hex[:12]}"

            await self.settings_service.log_consent(
                db,
                event_type="meeting_start",
                scope="audio_processing",
                granted=req.user_consent_granted,
                details=f"platform={req.platform};client_confirmed={req.client_consent_confirmed};store={bool(req.store_transcripts)}",
            )

        mode = req.mode.value
        enable_outgoing = mode in ("bidirectional", "bn_to_en", "transcript_only", "tts_only")
        enable_incoming = mode in ("bidirectional", "en_to_bn", "transcript_only")
        response_audio = mode != "transcript_only"

        self._echo_guard_enabled = cfg.echo_guard_enabled
        # Check whether loopback and headphones point to the same physical device
        hp_dev = self.device_manager.find_device(cfg.headphones_output_id)
        lb_dev = self.device_manager.find_device(cfg.loopback_input_id)
        self._same_loopback_endpoint = bool(
            not hp_dev
            or not lb_dev
            or hp_dev.name.lower().split("(")[0].strip() in lb_dev.name.lower()
        )

        self.runtime = ActiveMeetingRuntime(
            meeting_id=meeting_id,
            title=req.title,
            platform=req.platform,
            mode=mode,
            tone=req.tone.value,
            vad_mode=cfg.vad_mode,
            started_monotonic=time.monotonic(),
            active=True,
            paused=False,
            auto_delivery_enabled=cfg.auto_delivery_enabled,
            preview_sensitive_info=cfg.preview_sensitive_info,
            warn_uncertain_numbers=cfg.warn_uncertain_numbers,
            store_transcripts=bool(req.store_transcripts or cfg.store_transcripts_by_default),
        )

        # Start isolated output streams (virtual mic + private headphones)
        self.output_service.start(
            virtual_mic_id=cfg.virtual_mic_output_id,
            headphones_id=cfg.headphones_output_id,
            outgoing_gain=cfg.outgoing_gain,
            incoming_gain=cfg.incoming_gain,
            speech_speed=cfg.speech_speed,
            enable_outgoing=enable_outgoing and response_audio,
            enable_incoming=enable_incoming and response_audio,
        )

        # Start Gemini Live dual sessions
        await self.gemini_manager.start(
            api_key=api_key,
            enable_outgoing=enable_outgoing,
            enable_incoming=enable_incoming,
            outgoing_options=LiveSessionOptions(
                model=cfg.live_model,
                voice_name=cfg.outgoing_voice,
                tone=req.tone.value,
                response_audio=response_audio,
                improve_grammar=cfg.improve_grammar,
                mix_language=cfg.mix_language_support,
                glossary=glossary_payload,
            ),
            incoming_options=LiveSessionOptions(
                model=cfg.live_model,
                voice_name=cfg.incoming_voice,
                tone=req.tone.value,
                response_audio=response_audio,
                improve_grammar=False,
                mix_language=True,
                glossary=glossary_payload,
            ),
        )

        # Start capture streams (skip mic capture in pure TTS mode)
        audio_cfg = AudioConfig(
            input_sample_rate=self.settings.audio_input_sample_rate,
            output_sample_rate=self.settings.audio_output_sample_rate,
            chunk_ms=self.settings.audio_chunk_ms,
            enable_noise_suppression=cfg.noise_suppression_enabled,
            noise_suppression_strength=cfg.noise_suppression_strength,
            enable_agc=cfg.agc_enabled,
            enable_echo_guard=cfg.echo_guard_enabled,
            input_gain=cfg.input_gain,
        )
        try:
            self.input_service.start(
                config=audio_cfg,
                mic_device_id=cfg.physical_mic_id,
                loopback_device_id=cfg.loopback_input_id,
                enable_mic=enable_outgoing and mode != "tts_only",
                enable_loopback=enable_incoming,
            )
            self.recovery.mark_status("audio_input", "healthy", "Capturing audio")
            self.recovery.mark_status("audio_output", "healthy", "Routing active")
        except Exception as exc:
            self.recovery.mark_status(
                "audio_input", "error", "Failed to open audio device", error=str(exc)
            )
            logger.warning("Could not open hardware audio stream", error=str(exc))

        state = self.get_state()
        await self.broadcast({"type": "session_state", "data": state.model_dump()})
        return state

    async def stop_meeting(self) -> LiveSessionStateOut:
        if not self.runtime.active:
            return self.get_state()

        duration = int(max(0.0, time.monotonic() - self.runtime.started_monotonic))
        avg_lat = (
            sum(self.runtime.latency_samples) / len(self.runtime.latency_samples)
            if self.runtime.latency_samples
            else 0.0
        )
        meeting_id = self.runtime.meeting_id
        should_persist = (
            self.runtime.store_transcripts
            and meeting_id
            and not meeting_id.startswith("ephemeral-")
        )

        self.input_service.stop()
        self.output_service.stop()
        await self.gemini_manager.stop()
        self.recovery.mark_status("audio_input", "idle", "Stopped")
        self.recovery.mark_status("audio_output", "idle", "Stopped")

        if should_persist and meeting_id:
            session_factory = get_session_factory()
            async with session_factory() as db:
                await self.meeting_service.finish(
                    db,
                    meeting_id,
                    duration_seconds=duration,
                    avg_latency_ms=avg_lat,
                    input_tokens=self.runtime.input_tokens,
                    output_tokens=self.runtime.output_tokens,
                )

        self.runtime = ActiveMeetingRuntime()
        state = self.get_state()
        await self.broadcast({"type": "session_state", "data": state.model_dump()})
        return state

    async def pause(self) -> LiveSessionStateOut:
        self.runtime.paused = True
        self.input_service.set_mic_muted(True)
        self.input_service.set_loopback_muted(True)
        state = self.get_state()
        await self.broadcast({"type": "session_state", "data": state.model_dump()})
        return state

    async def resume(self) -> LiveSessionStateOut:
        self.runtime.paused = False
        self.input_service.set_mic_muted(False)
        self.input_service.set_loopback_muted(False)
        state = self.get_state()
        await self.broadcast({"type": "session_state", "data": state.model_dump()})
        return state

    async def update_controls(
        self,
        *,
        mode: str | None = None,
        tone: str | None = None,
        mute_outgoing_tts: bool | None = None,
        mute_incoming_tts: bool | None = None,
        push_to_talk_active: bool | None = None,
        auto_delivery_enabled: bool | None = None,
    ) -> LiveSessionStateOut:
        if mode is not None:
            self.runtime.mode = mode
        if tone is not None:
            self.runtime.tone = tone
        if mute_outgoing_tts is not None:
            self.runtime.mute_outgoing_tts = mute_outgoing_tts
            self.output_service.set_mute_outgoing(mute_outgoing_tts)
        if mute_incoming_tts is not None:
            self.runtime.mute_incoming_tts = mute_incoming_tts
            self.output_service.set_mute_incoming(mute_incoming_tts)
        if push_to_talk_active is not None:
            self.runtime.push_to_talk_active = push_to_talk_active
        if auto_delivery_enabled is not None:
            self.runtime.auto_delivery_enabled = auto_delivery_enabled
        state = self.get_state()
        await self.broadcast({"type": "session_state", "data": state.model_dump()})
        return state

    async def deliver_approved_preview(self, text: str) -> None:
        """Manually approve & speak a previewed sensitive message to client."""
        self.runtime.pending_preview_text = None
        if text.strip():
            await self.gemini_manager.send_outgoing_text(
                f"Speak this exact English message clearly to the client: {text.strip()}"
            )
        await self.broadcast({"type": "session_state", "data": self.get_state().model_dump()})

    async def reject_preview(self) -> None:
        self.runtime.pending_preview_text = None
        await self.broadcast({"type": "session_state", "data": self.get_state().model_dump()})

    def _on_audio_capture_thread(
        self,
        channel: Literal["mic", "loopback"],
        pcm_bytes: bytes,
        level: AudioLevel,
    ) -> None:
        """Runs on audio callback thread — MUST be fast and non-blocking."""
        if not self.runtime.active or self.runtime.paused:
            return

        if channel == "mic":
            if self.runtime.vad_mode == "push_to_talk" and not self.runtime.push_to_talk_active:
                return
            if self.loop_guard.should_gate_mic_echo(
                pcm_bytes, echo_guard_enabled=self._echo_guard_enabled
            ):
                return
            self.gemini_manager.push_outgoing_pcm(pcm_bytes)
        else:
            if self.loop_guard.should_gate_loopback_frame(
                pcm_bytes,
                same_endpoint=self._same_loopback_endpoint,
            ):
                return
            self.gemini_manager.push_incoming_pcm(pcm_bytes)

        # Throttle UI audio-level broadcasts to ~12 Hz to keep CPU low
        now = time.monotonic()
        if self._event_loop and (now - self.runtime.last_level_emit) >= 0.08:
            self.runtime.last_level_emit = now
            asyncio.run_coroutine_threadsafe(
                self.broadcast({"type": "audio_level", "data": level.to_dict()}),
                self._event_loop,
            )

    async def _on_gemini_audio(
        self, direction: Literal["outgoing", "incoming"], pcm24k: bytes
    ) -> None:
        if not self.runtime.active or self.runtime.paused:
            return
        if direction == "outgoing":
            if self.runtime.mute_outgoing_tts or not self.runtime.auto_delivery_enabled:
                return
            self.loop_guard.notify_outgoing_tts_playback(pcm24k)
            level = self.output_service.play_outgoing_en(pcm24k)
            await self.broadcast({"type": "audio_level", "data": level.to_dict()})
        else:
            if self.runtime.mute_incoming_tts:
                return
            self.loop_guard.notify_incoming_tts_playback(pcm24k)
            level = self.output_service.play_incoming_bn(pcm24k)
            await self.broadcast({"type": "audio_level", "data": level.to_dict()})

    async def _on_gemini_transcript(
        self,
        direction: Literal["outgoing", "incoming"],
        source_text: str,
        translated_text: str,
        is_final: bool,
        latency_ms: float,
    ) -> None:
        check_text = translated_text or source_text
        if is_final and self.loop_guard.is_duplicate_transcript(check_text):
            return

        if latency_ms > 0:
            self.runtime.latency_samples.append(latency_ms)

        report = analyze_translation_safety(
            source_text,
            translated_text,
            preview_sensitive_info=self.runtime.preview_sensitive_info,
            warn_uncertain_numbers=self.runtime.warn_uncertain_numbers,
        )
        if direction == "outgoing" and report.requires_preview:
            self.runtime.pending_preview_text = translated_text

        entry_id = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "id": entry_id,
            "meeting_id": self.runtime.meeting_id,
            "direction": direction,
            "speaker": "user" if direction == "outgoing" else "client",
            "source_language": "bn-BD" if direction == "outgoing" else "en-US",
            "target_language": "en-US" if direction == "outgoing" else "bn-BD",
            "source_text": source_text,
            "translated_text": translated_text,
            "latency_ms": latency_ms,
            "warning_flags": report.warnings,
            "requires_preview": report.requires_preview,
            "has_commitment_risk": report.has_commitment_risk,
            "is_final": is_final,
            "created_at": datetime.now(UTC).isoformat(),
        }
        await self.broadcast({"type": "transcript", "data": payload})

        if (
            is_final
            and self.runtime.store_transcripts
            and self.runtime.meeting_id
            and not self.runtime.meeting_id.startswith("ephemeral-")
        ):
            session_factory = get_session_factory()
            async with session_factory() as db:
                await self.transcript_service.save_entry(
                    db,
                    meeting_id=self.runtime.meeting_id,
                    direction=direction,
                    speaker=payload["speaker"],
                    source_language=payload["source_language"],
                    target_language=payload["target_language"],
                    source_text=source_text,
                    translated_text=translated_text,
                    latency_ms=latency_ms,
                    warning_flags=report.warnings,
                    is_final=True,
                )

    async def _on_gemini_usage(
        self,
        direction: Literal["outgoing", "incoming"],
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        self.runtime.input_tokens += input_tokens
        self.runtime.output_tokens += output_tokens
        session_factory = get_session_factory()
        async with session_factory() as db:
            await self.meeting_service.record_usage(
                db,
                meeting_id=(
                    None
                    if (
                        not self.runtime.meeting_id
                        or self.runtime.meeting_id.startswith("ephemeral-")
                    )
                    else self.runtime.meeting_id
                ),
                model=model,
                operation=f"live_{direction}",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        await self.broadcast(
            {
                "type": "usage_update",
                "data": {
                    "input_tokens": self.runtime.input_tokens,
                    "output_tokens": self.runtime.output_tokens,
                },
            }
        )

    async def _on_gemini_status(
        self,
        direction: Literal["outgoing", "incoming"],
        status: str,
        message: str,
    ) -> None:
        await self.broadcast(
            {
                "type": "service_status",
                "data": {
                    "component": f"gemini_{direction}",
                    "status": status,
                    "message": message,
                },
            }
        )
