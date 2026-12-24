"""Audio device & test request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AudioDeviceOut(BaseModel):
    id: str
    index: int
    name: str
    host_api: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: int
    is_default_input: bool
    is_default_output: bool
    is_loopback: bool
    is_virtual_cable: bool
    is_bluetooth: bool
    role_hints: list[str]
    health: str
    backend: str
    is_input: bool
    is_output: bool


class RoutingRecommendationOut(BaseModel):
    physical_mic_id: str | None
    virtual_mic_output_id: str | None
    headphones_output_id: str | None
    loopback_input_id: str | None
    vb_cable_detected: bool
    wasapi_available: bool
    meeting_app_mic_instruction: str
    meeting_app_speaker_instruction: str
    warnings: list[str]
    isolation_safe: bool


class AudioDevicesResponse(BaseModel):
    devices: list[AudioDeviceOut]
    recommendation: RoutingRecommendationOut
    backend_name: str


class AudioTestRequest(BaseModel):
    device_id: str | None = None
    target: str = Field(default="mic", pattern="^(mic|virtual_mic|headphones|loopback)$")
    duration_sec: float = Field(default=1.2, ge=0.2, le=4.0)
    frequency_hz: float = Field(default=523.25, ge=200.0, le=1200.0)


class AudioTestResponse(BaseModel):
    ok: bool
    target: str
    device_id: str | None = None
    signal_detected: bool | None = None
    peak: float | None = None
    avg_rms: float | None = None
    message: str
