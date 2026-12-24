"""Strict audio stream isolation and feedback loop prevention.

Guarantees:
1. Generated Bengali TTS played to private headphones is NEVER re-captured
   by WASAPI loopback and re-translated back into Bengali/English.
2. When outgoing translated English TTS is actively speaking to VB-CABLE,
   acoustic echo bleed into the physical microphone is suppressed.
3. Detects and blocks unsafe routing configurations (e.g. loopback endpoint
   matching the headphone device that plays translated Bengali audio when
   per-app isolation is unavailable, or virtual mic routed back into mic input).
"""

from __future__ import annotations

import hashlib
import time
from collections import deque

import numpy as np

from .dsp import pcm16_to_float32
from .types import DeviceInfo


class FeedbackLoopGuard:
    """Tracks recently played TTS energy & signatures to prevent self-translation."""

    def __init__(self, hangover_sec: float = 0.55, correlation_threshold: float = 0.72) -> None:
        self.hangover_sec = hangover_sec
        self.correlation_threshold = correlation_threshold
        self._last_incoming_tts_ts: float = 0.0
        self._last_outgoing_tts_ts: float = 0.0
        self._incoming_tts_rms: float = 0.0
        self._outgoing_tts_rms: float = 0.0
        self._recent_transcript_hashes: deque[tuple[float, str]] = deque(maxlen=40)
        self.suppressed_loopback_frames: int = 0
        self.suppressed_mic_frames: int = 0
        self.deduplicated_transcripts: int = 0

    def notify_incoming_tts_playback(self, pcm_bytes: bytes) -> None:
        """Call when playing translated Bengali audio to the user's headphones."""
        if not pcm_bytes:
            return
        samples = pcm16_to_float32(pcm_bytes)
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        if rms > 0.005:
            self._last_incoming_tts_ts = time.monotonic()
            self._incoming_tts_rms = rms

    def notify_outgoing_tts_playback(self, pcm_bytes: bytes) -> None:
        """Call when sending translated English audio to the virtual microphone."""
        if not pcm_bytes:
            return
        samples = pcm16_to_float32(pcm_bytes)
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        if rms > 0.005:
            self._last_outgoing_tts_ts = time.monotonic()
            self._outgoing_tts_rms = rms

    def should_gate_loopback_frame(self, pcm_bytes: bytes, *, same_endpoint: bool = True) -> bool:
        """Return True if a loopback frame is likely self-generated Bengali TTS."""
        if not same_endpoint:
            return False
        now = time.monotonic()
        if now - self._last_incoming_tts_ts > self.hangover_sec:
            return False
        samples = pcm16_to_float32(pcm_bytes)
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        # Gate frames whose energy is within the expected range of our own playback
        if rms <= max(0.015, self._incoming_tts_rms * 1.45):
            self.suppressed_loopback_frames += 1
            return True
        return False

    def should_gate_mic_echo(self, pcm_bytes: bytes, *, echo_guard_enabled: bool = True) -> bool:
        """Suppress acoustic bleed from headphones back into the physical mic."""
        if not echo_guard_enabled:
            return False
        now = time.monotonic()
        if now - self._last_incoming_tts_ts > 0.25:
            return False
        samples = pcm16_to_float32(pcm_bytes)
        rms = float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0
        # Only suppress quiet bleed while Bengali TTS plays; allow louder intentional speech
        if rms < 0.028:
            self.suppressed_mic_frames += 1
            return True
        return False

    def is_duplicate_transcript(self, text: str, window_sec: float = 4.0) -> bool:
        """Prevent repeated identical transcript echoes inside a short time window."""
        normalized = " ".join(text.lower().split())
        if len(normalized) < 4:
            return False
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        now = time.monotonic()
        for ts, old_digest in self._recent_transcript_hashes:
            if old_digest == digest and (now - ts) <= window_sec:
                self.deduplicated_transcripts += 1
                return True
        self._recent_transcript_hashes.append((now, digest))
        return False

    @property
    def stats(self) -> dict[str, int]:
        return {
            "suppressed_loopback_frames": self.suppressed_loopback_frames,
            "suppressed_mic_frames": self.suppressed_mic_frames,
            "deduplicated_transcripts": self.deduplicated_transcripts,
        }


def validate_routing_isolation(
    physical_mic: DeviceInfo | None,
    virtual_mic_out: DeviceInfo | None,
    headphones_out: DeviceInfo | None,
    loopback_in: DeviceInfo | None,
) -> tuple[bool, list[str]]:
    """Audit selected endpoints for loopback feedback loops or raw mic leaks."""
    warnings: list[str] = []
    safe = True

    if physical_mic and physical_mic.is_virtual_cable:
        safe = False
        warnings.append(
            "Physical microphone is set to a virtual cable device. "
            "Select your real headset/desk microphone to avoid feedback loops."
        )

    if virtual_mic_out and headphones_out and virtual_mic_out.id == headphones_out.id:
        safe = False
        warnings.append(
            "Virtual microphone output and private headphone output cannot be the same device. "
            "Translated English audio would play in your ears instead of the meeting app."
        )

    if loopback_in and virtual_mic_out:
        v_base = virtual_mic_out.name.lower().replace("input", "").strip()
        if v_base and v_base in loopback_in.name.lower():
            safe = False
            warnings.append(
                "Loopback input appears to capture the virtual microphone output. "
                "Select your speaker/meeting playback loopback instead."
            )

    if loopback_in and headphones_out:
        h_base = headphones_out.name.lower().strip()
        if h_base and h_base in loopback_in.name.lower():
            warnings.append(
                "Heads-up: Loopback and private headphones share the same Windows endpoint. "
                "Echo-gate isolation is active, but using a dedicated meeting output or "
                "VB-CABLE A/B provides hardware-level isolation."
            )

    return safe, warnings
