"""Asynchronous audio capture wrappers for microphone and WASAPI loopback."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Literal

from .base import AudioBackend, AudioStreamHandle
from .dsp import AudioProcessorPipeline
from .types import AudioConfig, AudioLevel

logger = logging.getLogger("linguabridge.audio.capture")

ChunkHandler = Callable[[bytes, AudioLevel], None]


class ManagedCaptureStream:
    """Bridges PortAudio/WASAPI callback threads safely into asyncio pipelines."""

    def __init__(
        self,
        backend: AudioBackend,
        channel: Literal["mic", "loopback"],
        config: AudioConfig,
        on_chunk: ChunkHandler,
        *,
        device_id: str | None = None,
        is_loopback: bool = False,
    ) -> None:
        self.backend = backend
        self.channel = channel
        self.config = config
        self.on_chunk = on_chunk
        self.device_id = device_id
        self.is_loopback = is_loopback
        self._handle: AudioStreamHandle | None = None
        self._muted = False
        self.pipeline = AudioProcessorPipeline(
            target_sample_rate=config.input_sample_rate,
            enable_noise_suppression=config.enable_noise_suppression if channel == "mic" else False,
            noise_suppression_strength=config.noise_suppression_strength,
            enable_agc=config.enable_agc,
            agc_target_rms=config.agc_target_rms,
            vad_energy_threshold=config.vad_energy_threshold,
            vad_hangover_ms=config.vad_hangover_ms,
            chunk_ms=config.chunk_ms,
        )
        self.pipeline.manual_gain = config.input_gain

    def start(self) -> None:
        if self._handle and self._handle.is_active:
            return
        frames = int(self.config.input_sample_rate * self.config.chunk_ms / 1000)

        def _callback(raw_pcm: bytes, src_rate: int) -> None:
            if self._muted:
                return
            channels = self._handle.channels if self._handle else 1
            processed_pcm, level = self.pipeline.process_input_pcm(
                raw_pcm,
                src_sample_rate=src_rate,
                src_channels=channels,
                channel=self.channel,
            )
            self.on_chunk(processed_pcm, level)

        self._handle = self.backend.open_input_stream(
            device_id=self.device_id,
            sample_rate=self.config.input_sample_rate,
            channels=2 if self.is_loopback else 1,
            frames_per_buffer=frames,
            callback=_callback,
            is_loopback=self.is_loopback,
        )
        self._handle.start()
        logger.info("Started %s capture stream (device=%s)", self.channel, self.device_id)

    def set_muted(self, muted: bool) -> None:
        self._muted = muted

    def set_gain(self, gain: float) -> None:
        self.pipeline.manual_gain = max(0.0, min(3.0, gain))

    def stop(self) -> None:
        if self._handle:
            try:
                self._handle.close()
            except Exception as exc:
                logger.warning("Error closing %s stream: %s", self.channel, exc)
            self._handle = None
            logger.info("Stopped %s capture stream", self.channel)

    @property
    def is_active(self) -> bool:
        return bool(self._handle and self._handle.is_active)


async def sample_device_level(
    backend: AudioBackend,
    device_id: str | None,
    *,
    is_loopback: bool = False,
    duration_sec: float = 1.5,
) -> dict[str, float | bool]:
    """Capture a short snippet from a device to verify audio health & signal level."""
    peaks: list[float] = []
    rms_values: list[float] = []
    config = AudioConfig()

    def _on_chunk(_pcm: bytes, level: AudioLevel) -> None:
        peaks.append(level.peak)
        rms_values.append(level.rms)

    stream = ManagedCaptureStream(
        backend=backend,
        channel="loopback" if is_loopback else "mic",
        config=config,
        on_chunk=_on_chunk,
        device_id=device_id,
        is_loopback=is_loopback,
    )
    try:
        stream.start()
        await asyncio.sleep(max(0.2, min(5.0, duration_sec)))
    finally:
        stream.stop()

    max_peak = max(peaks) if peaks else 0.0
    avg_rms = (sum(rms_values) / len(rms_values)) if rms_values else 0.0
    return {
        "ok": True,
        "peak": round(max_peak, 4),
        "avg_rms": round(avg_rms, 4),
        "signal_detected": max_peak > 0.01,
    }
