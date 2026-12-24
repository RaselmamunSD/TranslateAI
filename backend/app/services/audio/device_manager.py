"""Audio device manager wrapping linguabridge_audio discovery & tests."""

from __future__ import annotations

from typing import cast

from linguabridge_audio import (
    AudioBackend,
    DeviceInfo,
    RoutingRecommendation,
    build_routing_recommendation,
    create_audio_backend,
    play_test_tone,
    sample_device_level,
)

from app.core.config import Settings


class AudioDeviceManager:
    """Enumerates host audio devices, checks VB-CABLE, and runs diagnostics."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.backend: AudioBackend = create_audio_backend(
            allow_mock_fallback=settings.audio_allow_system_mock_fallback
        )

    def refresh_devices(self) -> list[DeviceInfo]:
        return cast(list[DeviceInfo], self.backend.list_devices())

    def get_devices_and_recommendation(self) -> tuple[list[DeviceInfo], RoutingRecommendation]:
        devices = self.refresh_devices()
        rec = build_routing_recommendation(devices)
        return devices, rec

    def find_device(self, device_id: str | None) -> DeviceInfo | None:
        if not device_id:
            return None
        for dev in self.refresh_devices():
            if dev.id == device_id:
                return dev
        return None

    async def test_capture(
        self, device_id: str | None, *, is_loopback: bool = False, duration_sec: float = 1.2
    ) -> dict[str, object]:
        result = await sample_device_level(
            self.backend,
            device_id,
            is_loopback=is_loopback,
            duration_sec=duration_sec,
        )
        return dict(result)

    def test_playback(
        self, device_id: str | None, *, frequency_hz: float = 523.25
    ) -> dict[str, object]:
        return cast(
            dict[str, object],
            play_test_tone(self.backend, device_id, frequency_hz=frequency_hz),
        )

    def close(self) -> None:
        self.backend.close()
