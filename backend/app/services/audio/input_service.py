"""Manages physical microphone and WASAPI loopback capture streams."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from linguabridge_audio import AudioBackend, AudioConfig, AudioLevel, ManagedCaptureStream

PCMLevelCallback = Callable[[Literal["mic", "loopback"], bytes, AudioLevel], None]


class AudioInputService:
    """Starts/stops isolated mic and loopback capture with live DSP settings."""

    def __init__(self, backend: AudioBackend, on_pcm: PCMLevelCallback) -> None:
        self.backend = backend
        self.on_pcm = on_pcm
        self._mic_stream: ManagedCaptureStream | None = None
        self._loopback_stream: ManagedCaptureStream | None = None

    def start(
        self,
        *,
        config: AudioConfig,
        mic_device_id: str | None,
        loopback_device_id: str | None,
        enable_mic: bool,
        enable_loopback: bool,
    ) -> None:
        self.stop()
        if enable_mic:
            self._mic_stream = ManagedCaptureStream(
                backend=self.backend,
                channel="mic",
                config=config,
                on_chunk=lambda pcm, lvl: self.on_pcm("mic", pcm, lvl),
                device_id=mic_device_id,
                is_loopback=False,
            )
            self._mic_stream.start()
        if enable_loopback:
            self._loopback_stream = ManagedCaptureStream(
                backend=self.backend,
                channel="loopback",
                config=config,
                on_chunk=lambda pcm, lvl: self.on_pcm("loopback", pcm, lvl),
                device_id=loopback_device_id,
                is_loopback=True,
            )
            self._loopback_stream.start()

    def set_mic_muted(self, muted: bool) -> None:
        if self._mic_stream:
            self._mic_stream.set_muted(muted)

    def set_loopback_muted(self, muted: bool) -> None:
        if self._loopback_stream:
            self._loopback_stream.set_muted(muted)

    def set_input_gain(self, gain: float) -> None:
        if self._mic_stream:
            self._mic_stream.set_gain(gain)

    def stop(self) -> None:
        if self._mic_stream:
            self._mic_stream.stop()
            self._mic_stream = None
        if self._loopback_stream:
            self._loopback_stream.stop()
            self._loopback_stream = None

    @property
    def is_running(self) -> bool:
        return bool(
            (self._mic_stream and self._mic_stream.is_active)
            or (self._loopback_stream and self._loopback_stream.is_active)
        )
