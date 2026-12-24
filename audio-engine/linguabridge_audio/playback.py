"""Managed PCM24kHz audio output streams for virtual mic and private headphones."""

from __future__ import annotations

import logging
import threading
from typing import Literal

import numpy as np

from .base import AudioBackend, AudioOutputHandle
from .dsp import (
    apply_speed,
    compute_level,
    float32_to_pcm16,
    generate_test_tone_pcm16,
    pcm16_to_float32,
    resample_linear,
)
from .jitter_buffer import PCMJitterBuffer
from .types import AudioLevel

logger = logging.getLogger("linguabridge.audio.playback")


class ManagedOutputStream:
    """Writes Gemini 24kHz PCM audio to a target output endpoint with gain/speed/jitter."""

    def __init__(
        self,
        backend: AudioBackend,
        channel: Literal["outgoing_tts", "incoming_tts"],
        *,
        device_id: str | None = None,
        source_sample_rate: int = 24000,
        gain: float = 1.0,
        speech_speed: float = 1.0,
    ) -> None:
        self.backend = backend
        self.channel = channel
        self.device_id = device_id
        self.source_sample_rate = source_sample_rate
        self.gain = gain
        self.speech_speed = speech_speed
        self._muted = False
        self._handle: AudioOutputHandle | None = None
        self._lock = threading.Lock()
        self.jitter = PCMJitterBuffer(sample_rate=source_sample_rate)

    def start(self) -> None:
        with self._lock:
            if self._handle is not None:
                return
            self._handle = self.backend.open_output_stream(
                device_id=self.device_id,
                sample_rate=self.source_sample_rate,
                channels=1,
                frames_per_buffer=960,
            )
            logger.info("Opened %s output stream (device=%s)", self.channel, self.device_id)

    def write_pcm24k(self, pcm_bytes: bytes) -> AudioLevel:
        """Process gain/speed/resampling and send audio immediately to the device."""
        if not pcm_bytes or self._muted:
            return AudioLevel(channel=self.channel, rms=0.0, peak=0.0, dbfs=-96.0, is_speech=False)

        samples = pcm16_to_float32(pcm_bytes)
        if abs(self.speech_speed - 1.0) >= 0.02:
            samples = apply_speed(samples, self.speech_speed)
        if abs(self.gain - 1.0) > 1e-3:
            samples = np.clip(samples * max(0.0, min(2.5, self.gain)), -1.0, 1.0).astype(np.float32)

        level = compute_level(samples, channel=self.channel, is_speech=True)

        with self._lock:
            if self._handle is None:
                self.start()
            handle = self._handle
            if handle is None:
                return level
            out_samples = samples
            if handle.sample_rate != self.source_sample_rate:
                out_samples = resample_linear(samples, self.source_sample_rate, handle.sample_rate)
            out_bytes = float32_to_pcm16(out_samples)
            try:
                handle.write(out_bytes)
            except Exception as exc:
                logger.warning("Failed writing audio to %s: %s", self.channel, exc)
        return level

    def flush(self) -> int:
        return self.jitter.flush()

    def set_muted(self, muted: bool) -> None:
        self._muted = muted
        if muted:
            self.jitter.flush()

    def set_gain(self, gain: float) -> None:
        self.gain = max(0.0, min(2.5, gain))

    def set_speed(self, speed: float) -> None:
        self.speech_speed = max(0.75, min(1.5, speed))

    def stop(self) -> None:
        with self._lock:
            if self._handle:
                try:
                    self._handle.close()
                except Exception as exc:
                    logger.warning("Error closing %s output stream: %s", self.channel, exc)
                self._handle = None
                logger.info("Stopped %s output stream", self.channel)


def play_test_tone(
    backend: AudioBackend,
    device_id: str | None,
    *,
    frequency_hz: float = 523.25,
    duration_sec: float = 0.55,
) -> dict[str, object]:
    """Play a gentle chime on an output device (virtual mic or headphones)."""
    handle = backend.open_output_stream(
        device_id=device_id,
        sample_rate=24000,
        channels=1,
        frames_per_buffer=960,
    )
    try:
        tone = generate_test_tone_pcm16(
            frequency_hz=frequency_hz,
            duration_sec=duration_sec,
            sample_rate=24000,
        )
        if handle.sample_rate != 24000:
            samples = pcm16_to_float32(tone)
            tone = float32_to_pcm16(resample_linear(samples, 24000, handle.sample_rate))
        handle.write(tone)
        return {
            "ok": True,
            "device_id": device_id,
            "frequency_hz": frequency_hz,
            "duration_sec": duration_sec,
        }
    finally:
        handle.close()
