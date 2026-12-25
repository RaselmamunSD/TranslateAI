"""Receive-only audio capture service for the AI Interview Assistant.

STRICT ISOLATION GUARANTEE:
- In live interview mode, captures ONLY incoming interviewer audio via WASAPI loopback.
- In mock interview mode, optionally captures the candidate's microphone for practice.
- NEVER opens an output stream to VB-CABLE or transmits AI answers into a meeting.
"""

from __future__ import annotations

from collections.abc import Callable

from linguabridge_audio import AudioBackend, AudioConfig, AudioLevel, ManagedCaptureStream

PCMHandler = Callable[[bytes, AudioLevel], None]


class InterviewAudioService:
    """Wraps ManagedCaptureStream strictly in receive-only mode."""

    def __init__(self, backend: AudioBackend, on_pcm: PCMHandler) -> None:
        self.backend = backend
        self.on_pcm = on_pcm
        self._stream: ManagedCaptureStream | None = None
        self.source_kind: str = "idle"

    def start_loopback(
        self,
        *,
        loopback_device_id: str | None,
        config: AudioConfig,
    ) -> None:
        """Capture interviewer speech from system playback (zero output streams)."""
        self.stop()
        self._stream = ManagedCaptureStream(
            backend=self.backend,
            channel="loopback",
            config=config,
            on_chunk=self.on_pcm,
            device_id=loopback_device_id,
            is_loopback=True,
        )
        self._stream.start()
        self.source_kind = "loopback"

    def start_mock_mic(
        self,
        *,
        mic_device_id: str | None,
        config: AudioConfig,
    ) -> None:
        """Capture candidate speech strictly for Mock Interview practice."""
        self.stop()
        self._stream = ManagedCaptureStream(
            backend=self.backend,
            channel="mic",
            config=config,
            on_chunk=self.on_pcm,
            device_id=mic_device_id,
            is_loopback=False,
        )
        self._stream.start()
        self.source_kind = "mock_mic"

    def set_paused(self, paused: bool) -> None:
        if self._stream:
            self._stream.set_muted(paused)

    def stop(self) -> None:
        if self._stream:
            self._stream.stop()
            self._stream = None
        self.source_kind = "idle"

    @property
    def is_active(self) -> bool:
        return bool(self._stream and self._stream.is_active)
