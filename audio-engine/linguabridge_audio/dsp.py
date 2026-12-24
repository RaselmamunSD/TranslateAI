"""Pure-NumPy low-latency DSP utilities for LinguaBridge AI.

Includes:
- PCM16 <-> float32 conversion
- Stereo/multi-channel downmix to mono
- High-speed linear resampling (e.g. 48kHz <-> 16kHz <-> 24kHz)
- RMS / peak / dBFS metering
- Adaptive noise gate / soft spectral noise suppression
- Automatic Gain Control (AGC) with soft limiter
- Energy + hangover Voice Activity Detection (with optional webrtcvad)
- Playback speech speed adjustment
- Test sine-wave generator
"""

from __future__ import annotations

import contextlib
import math
from typing import Literal

import numpy as np

from .types import AudioLevel

try:
    import webrtcvad  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - optional native wheel
    webrtcvad = None


def pcm16_to_float32(pcm: bytes) -> np.ndarray:
    """Convert little-endian int16 PCM bytes to float32 in [-1.0, 1.0]."""
    if not pcm:
        return np.empty(0, dtype=np.float32)
    even_len = len(pcm) - (len(pcm) % 2)
    samples = np.frombuffer(pcm[:even_len], dtype="<i2").astype(np.float32)
    return samples / 32768.0


def float32_to_pcm16(samples: np.ndarray) -> bytes:
    """Clip float32 audio to [-1.0, 1.0] and serialize as little-endian int16 PCM."""
    if samples.size == 0:
        return b""
    clipped = np.clip(samples, -1.0, 1.0)
    int_samples = (clipped * 32767.0).astype("<i2")
    return int_samples.tobytes()


def downmix_to_mono(samples: np.ndarray, channels: int) -> np.ndarray:
    """Downmix interleaved multi-channel audio to mono."""
    if channels <= 1 or samples.size == 0:
        return samples
    usable = (samples.size // channels) * channels
    reshaped = samples[:usable].reshape(-1, channels)
    return reshaped.mean(axis=1, dtype=np.float32)


def resample_linear(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Resample 1D float32 audio cleanly with linear interpolation."""
    if samples.size == 0 or src_rate == dst_rate or src_rate <= 0 or dst_rate <= 0:
        return samples.astype(np.float32, copy=False)
    ratio = dst_rate / src_rate
    dst_len = max(1, int(round(samples.size * ratio)))
    src_positions = np.arange(samples.size, dtype=np.float64)
    dst_positions = np.linspace(0, samples.size - 1, dst_len, dtype=np.float64)
    return np.interp(dst_positions, src_positions, samples).astype(np.float32)


def apply_speed(samples: np.ndarray, speed: float) -> np.ndarray:
    """Adjust speech playback rate safely within [0.75, 1.5]."""
    clamped = max(0.75, min(1.5, float(speed)))
    if abs(clamped - 1.0) < 0.02 or samples.size < 2:
        return samples
    dst_len = max(1, int(round(samples.size / clamped)))
    src_pos = np.arange(samples.size, dtype=np.float64)
    dst_pos = np.linspace(0, samples.size - 1, dst_len, dtype=np.float64)
    return np.interp(dst_pos, src_pos, samples).astype(np.float32)


def compute_level(
    samples: np.ndarray,
    channel: Literal["mic", "loopback", "outgoing_tts", "incoming_tts"],
    is_speech: bool = False,
) -> AudioLevel:
    """Calculate RMS, peak, dBFS, and clipping indicators."""
    if samples.size == 0:
        return AudioLevel(channel=channel, rms=0.0, peak=0.0, dbfs=-96.0, is_speech=False)
    rms = float(np.sqrt(np.mean(np.square(samples))))
    peak = float(np.max(np.abs(samples)))
    dbfs = 20.0 * math.log10(max(rms, 1e-5))
    return AudioLevel(
        channel=channel,
        rms=min(1.0, rms),
        peak=min(1.0, peak),
        dbfs=max(-96.0, min(0.0, dbfs)),
        is_speech=is_speech,
        clipped=peak >= 0.98,
    )


class NoiseSuppressor:
    """Adaptive RMS noise gate with smooth attack/release for low-CPU cleanup."""

    def __init__(self, strength: float = 0.6) -> None:
        self.strength = max(0.0, min(1.0, strength))
        self._noise_floor: float = 0.004
        self._gain: float = 1.0

    def process(self, samples: np.ndarray) -> np.ndarray:
        if samples.size == 0 or self.strength <= 0.0:
            return samples
        rms = float(np.sqrt(np.mean(np.square(samples))))
        # Track quiet segments to adapt the noise floor smoothly
        if rms < self._noise_floor * 1.6:
            self._noise_floor = 0.95 * self._noise_floor + 0.05 * rms
        threshold = max(0.005, self._noise_floor * (1.8 + self.strength * 2.2))
        if rms < threshold:
            attenuation = max(0.05, 1.0 - self.strength * 0.9)
            target_gain = attenuation * (rms / max(threshold, 1e-6))
        else:
            target_gain = 1.0
        # Smooth gain transitions to avoid clicking artifacts
        alpha = 0.35 if target_gain > self._gain else 0.12
        self._gain = (1.0 - alpha) * self._gain + alpha * target_gain
        return (samples * self._gain).astype(np.float32)


class AutomaticGainControl:
    """Lightweight AGC with soft knee clipping protection."""

    def __init__(self, target_rms: float = 0.12, max_gain: float = 6.0) -> None:
        self.target_rms = max(0.02, min(0.4, target_rms))
        self.max_gain = max_gain
        self._current_gain: float = 1.0

    def process(self, samples: np.ndarray, manual_gain: float = 1.0) -> np.ndarray:
        if samples.size == 0:
            return samples
        rms = float(np.sqrt(np.mean(np.square(samples))))
        if rms > 0.006:
            desired = min(self.max_gain, max(0.25, self.target_rms / rms))
            alpha = 0.08 if desired < self._current_gain else 0.04
            self._current_gain = (1.0 - alpha) * self._current_gain + alpha * desired
        boosted = samples * (self._current_gain * max(0.0, min(3.0, manual_gain)))
        # Soft tanh limiter prevents harsh digital clipping
        if float(np.max(np.abs(boosted))) > 0.92:
            boosted = np.tanh(boosted).astype(np.float32)
        return boosted.astype(np.float32)


class VoiceActivityDetector:
    """Hybrid VAD using WebRTC VAD when available, else adaptive energy + hangover."""

    def __init__(
        self,
        sample_rate: int = 16000,
        energy_threshold: float = 0.015,
        hangover_ms: int = 450,
        chunk_ms: int = 40,
        aggressiveness: int = 2,
    ) -> None:
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.hangover_chunks = max(1, int(math.ceil(hangover_ms / max(chunk_ms, 10))))
        self._remaining_hangover = 0
        self._vad = None
        if webrtcvad is not None and sample_rate in (8000, 16000, 32000, 48000):
            try:
                self._vad = webrtcvad.Vad(aggressiveness)
            except Exception:
                self._vad = None

    def is_speech(self, samples: np.ndarray) -> bool:
        if samples.size == 0:
            return False
        rms = float(np.sqrt(np.mean(np.square(samples))))
        detected = rms >= self.energy_threshold

        # Refine with WebRTC VAD on 20ms frame if available
        if self._vad is not None and detected:
            frame_len = int(self.sample_rate * 0.02)
            if samples.size >= frame_len:
                pcm = float32_to_pcm16(samples[:frame_len])
                with contextlib.suppress(Exception):
                    detected = bool(self._vad.is_speech(pcm, self.sample_rate))

        if detected:
            self._remaining_hangover = self.hangover_chunks
            return True
        if self._remaining_hangover > 0:
            self._remaining_hangover -= 1
            return True
        return False


class AudioProcessorPipeline:
    """Combines downmix, resample, noise suppression, AGC, VAD, and metering."""

    def __init__(
        self,
        target_sample_rate: int = 16000,
        enable_noise_suppression: bool = True,
        noise_suppression_strength: float = 0.6,
        enable_agc: bool = True,
        agc_target_rms: float = 0.12,
        vad_energy_threshold: float = 0.015,
        vad_hangover_ms: int = 450,
        chunk_ms: int = 40,
    ) -> None:
        self.target_sample_rate = target_sample_rate
        self.enable_noise_suppression = enable_noise_suppression
        self.enable_agc = enable_agc
        self.manual_gain = 1.0
        self.noise_suppressor = NoiseSuppressor(noise_suppression_strength)
        self.agc = AutomaticGainControl(target_rms=agc_target_rms)
        self.vad = VoiceActivityDetector(
            sample_rate=target_sample_rate,
            energy_threshold=vad_energy_threshold,
            hangover_ms=vad_hangover_ms,
            chunk_ms=chunk_ms,
        )

    def process_input_pcm(
        self,
        pcm: bytes,
        src_sample_rate: int,
        src_channels: int,
        channel: Literal["mic", "loopback"],
    ) -> tuple[bytes, AudioLevel]:
        samples = pcm16_to_float32(pcm)
        if src_channels > 1:
            samples = downmix_to_mono(samples, src_channels)
        if src_sample_rate != self.target_sample_rate:
            samples = resample_linear(samples, src_sample_rate, self.target_sample_rate)
        if self.enable_noise_suppression:
            samples = self.noise_suppressor.process(samples)
        if self.enable_agc:
            samples = self.agc.process(samples, manual_gain=self.manual_gain)
        elif abs(self.manual_gain - 1.0) > 1e-3:
            samples = np.clip(samples * self.manual_gain, -1.0, 1.0).astype(np.float32)

        speaking = self.vad.is_speech(samples)
        level = compute_level(samples, channel=channel, is_speech=speaking)
        return float32_to_pcm16(samples), level


def generate_test_tone_pcm16(
    frequency_hz: float = 440.0,
    duration_sec: float = 0.6,
    sample_rate: int = 24000,
    amplitude: float = 0.22,
) -> bytes:
    """Generate a smooth fade-in/fade-out sine tone for audio device checks."""
    num_samples = max(1, int(sample_rate * duration_sec))
    t = np.linspace(0.0, duration_sec, num_samples, endpoint=False, dtype=np.float32)
    wave = np.sin(2.0 * np.pi * frequency_hz * t) * amplitude
    fade_len = min(num_samples // 6, int(sample_rate * 0.04))
    if fade_len > 0:
        fade = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
        wave[:fade_len] *= fade
        wave[-fade_len:] *= fade[::-1]
    return float32_to_pcm16(wave)
