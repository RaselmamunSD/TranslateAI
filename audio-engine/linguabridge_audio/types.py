"""Core data models for the LinguaBridge AI audio engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal


class DeviceRole(StrEnum):
    PHYSICAL_MIC = "physical_mic"
    VIRTUAL_MIC_OUTPUT = "virtual_mic_output"
    HEADPHONES_OUTPUT = "headphones_output"
    LOOPBACK_INPUT = "loopback_input"
    OTHER = "other"


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    WARNING = "warning"
    ERROR = "error"
    DISCONNECTED = "disconnected"


class AudioBackendKind(StrEnum):
    WASAPI = "wasapi"
    SOUNDDEVICE = "sounddevice"
    PIPEWIRE = "pipewire"
    COREAUDIO = "coreaudio"
    VIRTUAL_MOCK = "virtual_mock"


@dataclass(slots=True)
class DeviceInfo:
    """Normalized cross-platform audio device descriptor."""

    id: str
    index: int
    name: str
    host_api: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: int
    is_default_input: bool = False
    is_default_output: bool = False
    is_loopback: bool = False
    is_virtual_cable: bool = False
    is_bluetooth: bool = False
    role_hints: list[DeviceRole] = field(default_factory=list)
    health: HealthStatus = HealthStatus.HEALTHY
    backend: AudioBackendKind = AudioBackendKind.SOUNDDEVICE

    @property
    def is_input(self) -> bool:
        return self.max_input_channels > 0 or self.is_loopback

    @property
    def is_output(self) -> bool:
        return self.max_output_channels > 0 and not self.is_loopback

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "index": self.index,
            "name": self.name,
            "host_api": self.host_api,
            "max_input_channels": self.max_input_channels,
            "max_output_channels": self.max_output_channels,
            "default_sample_rate": self.default_sample_rate,
            "is_default_input": self.is_default_input,
            "is_default_output": self.is_default_output,
            "is_loopback": self.is_loopback,
            "is_virtual_cable": self.is_virtual_cable,
            "is_bluetooth": self.is_bluetooth,
            "role_hints": [r.value for r in self.role_hints],
            "health": self.health.value,
            "backend": self.backend.value,
            "is_input": self.is_input,
            "is_output": self.is_output,
        }


@dataclass(slots=True)
class AudioConfig:
    """Pipeline configuration matching Gemini Live PCM requirements."""

    input_sample_rate: int = 16000
    output_sample_rate: int = 24000
    channels: int = 1
    chunk_ms: int = 40
    enable_noise_suppression: bool = True
    noise_suppression_strength: float = 0.6  # 0.0 - 1.0
    enable_agc: bool = True
    agc_target_rms: float = 0.12
    enable_echo_guard: bool = True
    vad_energy_threshold: float = 0.015
    vad_hangover_ms: int = 450
    input_gain: float = 1.0
    outgoing_output_gain: float = 1.0
    incoming_output_gain: float = 1.0
    speech_speed: float = 1.0  # 0.75 - 1.5

    @property
    def input_chunk_frames(self) -> int:
        return int(self.input_sample_rate * self.chunk_ms / 1000)

    @property
    def output_chunk_frames(self) -> int:
        return int(self.output_sample_rate * self.chunk_ms / 1000)


@dataclass(slots=True)
class AudioLevel:
    """Real-time audio meter sample."""

    channel: Literal["mic", "loopback", "outgoing_tts", "incoming_tts"]
    rms: float
    peak: float
    dbfs: float
    is_speech: bool
    clipped: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "channel": self.channel,
            "rms": round(self.rms, 4),
            "peak": round(self.peak, 4),
            "dbfs": round(self.dbfs, 1),
            "is_speech": self.is_speech,
            "clipped": self.clipped,
        }


@dataclass(slots=True)
class RoutingRecommendation:
    """Auto-detected routing guidance for meeting apps."""

    physical_mic_id: str | None
    virtual_mic_output_id: str | None
    headphones_output_id: str | None
    loopback_input_id: str | None
    vb_cable_detected: bool
    wasapi_available: bool
    meeting_app_mic_instruction: str
    meeting_app_speaker_instruction: str
    warnings: list[str] = field(default_factory=list)
    isolation_safe: bool = True

    def to_dict(self) -> dict[str, object]:
        return {
            "physical_mic_id": self.physical_mic_id,
            "virtual_mic_output_id": self.virtual_mic_output_id,
            "headphones_output_id": self.headphones_output_id,
            "loopback_input_id": self.loopback_input_id,
            "vb_cable_detected": self.vb_cable_detected,
            "wasapi_available": self.wasapi_available,
            "meeting_app_mic_instruction": self.meeting_app_mic_instruction,
            "meeting_app_speaker_instruction": self.meeting_app_speaker_instruction,
            "warnings": list(self.warnings),
            "isolation_safe": self.isolation_safe,
        }
