"""Thread-safe audio jitter buffer for smooth 24kHz PCM playback."""

from __future__ import annotations

import collections
import threading


class PCMJitterBuffer:
    """Buffers variable-sized Gemini audio chunks into fixed playback frames.

    Provides bounded latency (drops oldest bytes if buffer exceeds ``max_ms``)
    and clean flush support for instant cancellation / barge-in interruption.
    """

    def __init__(
        self,
        sample_rate: int = 24000,
        bytes_per_sample: int = 2,
        target_ms: int = 120,
        max_ms: int = 4000,
    ) -> None:
        self.sample_rate = sample_rate
        self.bytes_per_sample = bytes_per_sample
        self.bytes_per_second = sample_rate * bytes_per_sample
        self.target_bytes = int(self.bytes_per_second * target_ms / 1000)
        self.max_bytes = int(self.bytes_per_second * max_ms / 1000)
        self._buf: collections.deque[int] | bytearray = bytearray()
        self._lock = threading.Lock()
        self._primed = False
        self.dropped_bytes = 0

    def push(self, pcm_bytes: bytes) -> None:
        if not pcm_bytes:
            return
        with self._lock:
            self._buf.extend(pcm_bytes)
            if len(self._buf) > self.max_bytes:
                overflow = len(self._buf) - self.max_bytes
                overflow -= overflow % self.bytes_per_sample
                del self._buf[:overflow]
                self.dropped_bytes += overflow
            if len(self._buf) >= self.target_bytes:
                self._primed = True

    def pop(self, num_bytes: int) -> bytes:
        """Read up to ``num_bytes`` from buffer; returns silence if not primed."""
        aligned = num_bytes - (num_bytes % self.bytes_per_sample)
        with self._lock:
            if not self._primed:
                return b""
            if not self._buf:
                self._primed = False
                return b""
            take = min(aligned, len(self._buf))
            chunk = bytes(self._buf[:take])
            del self._buf[:take]
            if not self._buf:
                self._primed = False
            return chunk

    def flush(self) -> int:
        """Discard all queued audio (e.g., on mute, pause, or interruption)."""
        with self._lock:
            removed = len(self._buf)
            self._buf.clear()
            self._primed = False
            return removed

    @property
    def buffered_bytes(self) -> int:
        with self._lock:
            return len(self._buf)

    @property
    def buffered_ms(self) -> float:
        return (self.buffered_bytes / max(self.bytes_per_second, 1)) * 1000.0
