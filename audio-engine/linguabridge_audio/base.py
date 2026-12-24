"""Abstract cross-platform audio backend interfaces.

Windows uses PyAudioWPatch (WASAPI loopback) with sounddevice fallback.
Linux (PulseAudio/PipeWire) and macOS (CoreAudio/BlackHole) can implement
``AudioBackend`` without changing any upstream services.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable

from .types import AudioBackendKind, DeviceInfo

PCMCallback = Callable[[bytes, int], None]


class AudioBackend(ABC):
    """Contract for OS-specific audio enumeration, capture, and playback."""

    kind: AudioBackendKind

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the host OS audio backend is usable."""

    @abstractmethod
    def list_devices(self) -> list[DeviceInfo]:
        """Enumerate available audio inputs, outputs, and loopback endpoints."""

    @abstractmethod
    def open_input_stream(
        self,
        device_id: str | None,
        sample_rate: int,
        channels: int,
        frames_per_buffer: int,
        callback: PCMCallback,
        *,
        is_loopback: bool = False,
    ) -> AudioStreamHandle:
        """Open a non-blocking PCM16 input capture stream."""

    @abstractmethod
    def open_output_stream(
        self,
        device_id: str | None,
        sample_rate: int,
        channels: int,
        frames_per_buffer: int,
    ) -> AudioOutputHandle:
        """Open a PCM16 output playback stream."""

    def close(self) -> None:
        """Release any global backend resources."""
        return None


class AudioStreamHandle(ABC):
    """Handle representing an active audio capture stream."""

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @property
    @abstractmethod
    def sample_rate(self) -> int: ...

    @property
    @abstractmethod
    def channels(self) -> int: ...

    @property
    @abstractmethod
    def is_active(self) -> bool: ...


class AudioOutputHandle(ABC):
    """Handle representing an active audio playback stream."""

    @abstractmethod
    def write(self, pcm_bytes: bytes) -> None: ...

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @property
    @abstractmethod
    def sample_rate(self) -> int: ...

    @property
    @abstractmethod
    def channels(self) -> int: ...
