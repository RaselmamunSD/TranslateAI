"""Cross-platform audio backend discovery and device enumeration.

Order of preference on Windows 10/11:
1. PyAudioWPatch (native WASAPI + WASAPI loopback)
2. sounddevice (PortAudio)
3. Virtual fallback backend (keeps API/UI diagnostics running in headless CI/Docker)
"""

from __future__ import annotations

import contextlib
import logging
import platform
import threading
import time
from typing import Any

from .base import AudioBackend, AudioOutputHandle, AudioStreamHandle, PCMCallback
from .isolation import validate_routing_isolation
from .types import (
    AudioBackendKind,
    DeviceInfo,
    DeviceRole,
    HealthStatus,
    RoutingRecommendation,
)

logger = logging.getLogger("linguabridge.audio.devices")

_VIRTUAL_KEYWORDS = (
    "vb-audio",
    "cable input",
    "cable output",
    "virtual cable",
    "voicemeeter",
    "blackhole",
)
_BLUETOOTH_KEYWORDS = ("bluetooth", "airpods", "buds", "hands-free", "wh-1000", "bose qc")
_HEADPHONE_KEYWORDS = ("headphone", "headset", "earphone", "airpods", "buds")


def _classify_device(info: DeviceInfo) -> DeviceInfo:
    low = info.name.lower()
    info.is_virtual_cable = any(k in low for k in _VIRTUAL_KEYWORDS)
    info.is_bluetooth = any(k in low for k in _BLUETOOTH_KEYWORDS)

    hints: list[DeviceRole] = []
    if info.is_loopback:
        hints.append(DeviceRole.LOOPBACK_INPUT)
    elif info.is_virtual_cable and info.max_output_channels > 0:
        hints.append(DeviceRole.VIRTUAL_MIC_OUTPUT)
    elif info.is_virtual_cable and info.max_input_channels > 0:
        hints.append(DeviceRole.OTHER)
    elif info.max_input_channels > 0:
        hints.append(DeviceRole.PHYSICAL_MIC)
    if (
        info.max_output_channels > 0
        and not info.is_virtual_cable
        and not info.is_loopback
        and (any(k in low for k in _HEADPHONE_KEYWORDS) or info.is_default_output)
    ):
        hints.append(DeviceRole.HEADPHONES_OUTPUT)
    info.role_hints = hints or [DeviceRole.OTHER]

    if info.is_bluetooth:
        info.health = HealthStatus.WARNING
    else:
        info.health = HealthStatus.HEALTHY
    return info


class _PyAudioStreamHandle(AudioStreamHandle):
    def __init__(self, stream: Any, rate: int, ch: int) -> None:
        self._stream = stream
        self._rate = rate
        self._channels = ch
        self._active = False

    def start(self) -> None:
        self._stream.start_stream()
        self._active = True

    def stop(self) -> None:
        if self._active:
            self._stream.stop_stream()
            self._active = False

    def close(self) -> None:
        self.stop()
        self._stream.close()

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._channels

    @property
    def is_active(self) -> bool:
        return self._active


class _PyAudioOutputHandle(AudioOutputHandle):
    def __init__(self, stream: Any, rate: int, ch: int) -> None:
        self._stream = stream
        self._rate = rate
        self._channels = ch

    def write(self, pcm_bytes: bytes) -> None:
        if pcm_bytes:
            self._stream.write(pcm_bytes)

    def start(self) -> None:
        self._stream.start_stream()

    def stop(self) -> None:
        self._stream.stop_stream()

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._stream.stop_stream()
        self._stream.close()

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._channels


class PyAudioWPatchBackend(AudioBackend):
    """Windows WASAPI & loopback backend powered by PyAudioWPatch."""

    kind = AudioBackendKind.WASAPI

    def __init__(self) -> None:
        self._pa: Any = None
        try:
            import pyaudiowpatch as pyaudio  # type: ignore[import-untyped]

            self._pyaudio = pyaudio
            self._pa = pyaudio.PyAudio()
        except Exception as exc:
            logger.debug("PyAudioWPatch unavailable: %s", exc)
            self._pyaudio = None
            self._pa = None

    def is_available(self) -> bool:
        return self._pa is not None

    def list_devices(self) -> list[DeviceInfo]:
        if not self._pa:
            return []
        devices: list[DeviceInfo] = []
        default_in_idx = -1
        default_out_idx = -1
        wasapi_idx = -1
        try:
            wasapi = self._pa.get_host_api_info_by_type(self._pyaudio.paWASAPI)
            wasapi_idx = int(wasapi.get("index", -1))
            default_in_idx = int(wasapi.get("defaultInputDevice", -1))
            default_out_idx = int(wasapi.get("defaultOutputDevice", -1))
        except Exception:
            with contextlib.suppress(Exception):
                default_in_idx = int(self._pa.get_default_input_device_info().get("index", -1))
            with contextlib.suppress(Exception):
                default_out_idx = int(self._pa.get_default_output_device_info().get("index", -1))

        count = self._pa.get_device_count()
        for idx in range(count):
            try:
                raw = self._pa.get_device_info_by_index(idx)
                host_idx = int(raw.get("hostApi", -1))
                host_info = self._pa.get_host_api_info_by_index(host_idx)
                host_name = str(host_info.get("name", "Unknown"))
                # Prefer WASAPI endpoints when WASAPI is available to avoid duplicates
                if wasapi_idx != -1 and host_idx != wasapi_idx:
                    continue
                is_loopback = bool(raw.get("isLoopbackDevice", False))
                info = DeviceInfo(
                    id=f"wasapi:{idx}",
                    index=idx,
                    name=str(raw.get("name", f"Device {idx}")),
                    host_api=host_name,
                    max_input_channels=int(raw.get("maxInputChannels", 0)),
                    max_output_channels=int(raw.get("maxOutputChannels", 0)),
                    default_sample_rate=int(raw.get("defaultSampleRate", 48000)),
                    is_default_input=(idx == default_in_idx),
                    is_default_output=(idx == default_out_idx),
                    is_loopback=is_loopback,
                    backend=AudioBackendKind.WASAPI,
                )
                devices.append(_classify_device(info))
            except Exception:
                continue
        return devices

    def _resolve_index(self, device_id: str | None) -> int | None:
        if not device_id:
            return None
        try:
            return int(device_id.split(":")[-1])
        except ValueError:
            return None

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
        if not self._pa:
            raise RuntimeError("PyAudioWPatch backend is not available")
        idx = self._resolve_index(device_id)
        if idx is not None:
            dev_info = self._pa.get_device_info_by_index(idx)
            actual_rate = int(dev_info.get("defaultSampleRate", sample_rate))
            actual_channels = max(1, min(int(dev_info.get("maxInputChannels", channels)) or 1, 2))
        else:
            actual_rate = sample_rate
            actual_channels = channels

        def _cb(
            in_data: bytes, _frame_count: int, _time_info: dict, _status: int
        ) -> tuple[None, int]:
            if in_data:
                callback(in_data, actual_rate)
            return (None, self._pyaudio.paContinue)

        stream = self._pa.open(
            format=self._pyaudio.paInt16,
            channels=actual_channels,
            rate=actual_rate,
            input=True,
            input_device_index=idx,
            frames_per_buffer=frames_per_buffer,
            stream_callback=_cb,
            start=False,
        )
        return _PyAudioStreamHandle(stream, actual_rate, actual_channels)

    def open_output_stream(
        self,
        device_id: str | None,
        sample_rate: int,
        channels: int,
        frames_per_buffer: int,
    ) -> AudioOutputHandle:
        if not self._pa:
            raise RuntimeError("PyAudioWPatch backend is not available")
        idx = self._resolve_index(device_id)
        actual_rate = sample_rate
        if idx is not None:
            dev_info = self._pa.get_device_info_by_index(idx)
            actual_rate = int(dev_info.get("defaultSampleRate", sample_rate))
        stream = self._pa.open(
            format=self._pyaudio.paInt16,
            channels=channels,
            rate=actual_rate,
            output=True,
            output_device_index=idx,
            frames_per_buffer=frames_per_buffer,
            start=True,
        )
        return _PyAudioOutputHandle(stream, actual_rate, channels)

    def close(self) -> None:
        if self._pa:
            with contextlib.suppress(Exception):
                self._pa.terminate()
            self._pa = None


class _SoundDeviceStreamHandle(AudioStreamHandle):
    def __init__(self, stream: Any, rate: int, ch: int) -> None:
        self._stream = stream
        self._rate = rate
        self._channels = ch
        self._active = False

    def start(self) -> None:
        self._stream.start()
        self._active = True

    def stop(self) -> None:
        if self._active:
            self._stream.stop()
            self._active = False

    def close(self) -> None:
        self.stop()
        self._stream.close()

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._channels

    @property
    def is_active(self) -> bool:
        return self._active


class _SoundDeviceOutputHandle(AudioOutputHandle):
    def __init__(self, stream: Any, rate: int, ch: int) -> None:
        self._stream = stream
        self._rate = rate
        self._channels = ch

    def write(self, pcm_bytes: bytes) -> None:
        import numpy as np

        if not pcm_bytes:
            return
        even_len = len(pcm_bytes) - (len(pcm_bytes) % 2)
        arr = np.frombuffer(pcm_bytes[:even_len], dtype="<i2").reshape(-1, self._channels)
        self._stream.write(arr)

    def start(self) -> None:
        self._stream.start()

    def stop(self) -> None:
        self._stream.stop()

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self._stream.stop()
        self._stream.close()

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._channels


class SoundDeviceBackend(AudioBackend):
    """Cross-platform PortAudio backend via ``sounddevice``."""

    kind = AudioBackendKind.SOUNDDEVICE

    def __init__(self) -> None:
        try:
            import sounddevice as sd  # type: ignore[import-untyped]

            self._sd = sd
        except Exception as exc:
            logger.debug("sounddevice unavailable: %s", exc)
            self._sd = None

    def is_available(self) -> bool:
        return self._sd is not None

    def list_devices(self) -> list[DeviceInfo]:
        if not self._sd:
            return []
        devices: list[DeviceInfo] = []
        try:
            raw_list = self._sd.query_devices()
            hostapis = self._sd.query_hostapis()
            default_in, default_out = self._sd.default.device
        except Exception:
            return []
        for idx, raw in enumerate(raw_list):
            host_idx = int(raw.get("hostapi", 0))
            host_name = (
                str(hostapis[host_idx].get("name", "PortAudio"))
                if host_idx < len(hostapis)
                else "PortAudio"
            )
            info = DeviceInfo(
                id=f"sd:{idx}",
                index=idx,
                name=str(raw.get("name", f"Device {idx}")),
                host_api=host_name,
                max_input_channels=int(raw.get("max_input_channels", 0)),
                max_output_channels=int(raw.get("max_output_channels", 0)),
                default_sample_rate=int(raw.get("default_samplerate", 48000)),
                is_default_input=(idx == default_in),
                is_default_output=(idx == default_out),
                is_loopback=False,
                backend=AudioBackendKind.SOUNDDEVICE,
            )
            devices.append(_classify_device(info))
        return devices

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
        if not self._sd:
            raise RuntimeError("sounddevice backend is not available")
        idx = int(device_id.split(":")[-1]) if device_id else None

        def _cb(indata: Any, _frames: int, _time_info: Any, _status: Any) -> None:
            callback(indata.tobytes(), sample_rate)

        stream = self._sd.InputStream(
            samplerate=sample_rate,
            channels=channels,
            dtype="int16",
            blocksize=frames_per_buffer,
            device=idx,
            callback=_cb,
        )
        return _SoundDeviceStreamHandle(stream, sample_rate, channels)

    def open_output_stream(
        self,
        device_id: str | None,
        sample_rate: int,
        channels: int,
        frames_per_buffer: int,
    ) -> AudioOutputHandle:
        if not self._sd:
            raise RuntimeError("sounddevice backend is not available")
        idx = int(device_id.split(":")[-1]) if device_id else None
        stream = self._sd.OutputStream(
            samplerate=sample_rate,
            channels=channels,
            dtype="int16",
            blocksize=frames_per_buffer,
            device=idx,
        )
        stream.start()
        return _SoundDeviceOutputHandle(stream, sample_rate, channels)


class _SilentStreamHandle(AudioStreamHandle):
    """Non-hardware fallback stream for headless CI/Docker environments."""

    def __init__(self, rate: int, ch: int, frames: int, callback: PCMCallback) -> None:
        self._rate = rate
        self._ch = ch
        self._frames = frames
        self._callback = callback
        self._active = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def _run(self) -> None:
        silence = b"\x00" * (self._frames * self._ch * 2)
        interval = max(0.01, self._frames / max(self._rate, 1))
        while not self._stop_event.is_set():
            self._callback(silence, self._rate)
            time.sleep(interval)

    def start(self) -> None:
        if self._active:
            return
        self._active = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._active = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)

    def close(self) -> None:
        self.stop()

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._ch

    @property
    def is_active(self) -> bool:
        return self._active


class _NullOutputHandle(AudioOutputHandle):
    def __init__(self, rate: int, ch: int) -> None:
        self._rate = rate
        self._ch = ch

    def write(self, pcm_bytes: bytes) -> None:
        return None

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def close(self) -> None:
        return None

    @property
    def sample_rate(self) -> int:
        return self._rate

    @property
    def channels(self) -> int:
        return self._ch


class VirtualMockBackend(AudioBackend):
    """Graceful fallback when running in Docker, Linux CI, or without audio hardware."""

    kind = AudioBackendKind.VIRTUAL_MOCK

    def is_available(self) -> bool:
        return True

    def list_devices(self) -> list[DeviceInfo]:
        return [
            _classify_device(
                DeviceInfo(
                    id="mock:mic",
                    index=0,
                    name="System Microphone (No Hardware Detected)",
                    host_api="Virtual",
                    max_input_channels=1,
                    max_output_channels=0,
                    default_sample_rate=16000,
                    is_default_input=True,
                    backend=AudioBackendKind.VIRTUAL_MOCK,
                )
            ),
            _classify_device(
                DeviceInfo(
                    id="mock:vbcable",
                    index=1,
                    name="CABLE Input (VB-Audio Virtual Cable — Install Driver)",
                    host_api="Virtual",
                    max_input_channels=0,
                    max_output_channels=2,
                    default_sample_rate=48000,
                    is_virtual_cable=True,
                    backend=AudioBackendKind.VIRTUAL_MOCK,
                )
            ),
            _classify_device(
                DeviceInfo(
                    id="mock:headphones",
                    index=2,
                    name="Private Headphones (No Hardware Detected)",
                    host_api="Virtual",
                    max_input_channels=0,
                    max_output_channels=2,
                    default_sample_rate=48000,
                    is_default_output=True,
                    backend=AudioBackendKind.VIRTUAL_MOCK,
                )
            ),
            _classify_device(
                DeviceInfo(
                    id="mock:loopback",
                    index=3,
                    name="Speakers Loopback (No Hardware Detected)",
                    host_api="Virtual",
                    max_input_channels=2,
                    max_output_channels=0,
                    default_sample_rate=48000,
                    is_loopback=True,
                    backend=AudioBackendKind.VIRTUAL_MOCK,
                )
            ),
        ]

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
        return _SilentStreamHandle(sample_rate, channels, frames_per_buffer, callback)

    def open_output_stream(
        self,
        device_id: str | None,
        sample_rate: int,
        channels: int,
        frames_per_buffer: int,
    ) -> AudioOutputHandle:
        return _NullOutputHandle(sample_rate, channels)


def create_audio_backend(allow_mock_fallback: bool = True) -> AudioBackend:
    """Select the best available audio backend for the current OS."""
    system = platform.system().lower()
    if system == "windows":
        pa = PyAudioWPatchBackend()
        if pa.is_available():
            logger.info("Initialized PyAudioWPatch WASAPI backend")
            return pa
    sd = SoundDeviceBackend()
    if sd.is_available():
        devs = sd.list_devices()
        if devs:
            logger.info("Initialized sounddevice backend (%d devices)", len(devs))
            return sd
    if allow_mock_fallback:
        logger.warning("No live audio hardware backend found; using virtual mock backend")
        return VirtualMockBackend()
    raise RuntimeError("No audio backend available on this system")


def build_routing_recommendation(devices: list[DeviceInfo]) -> RoutingRecommendation:
    """Inspect enumerated devices and recommend an isolated meeting setup."""
    physical_mics = [
        d for d in devices if d.is_input and not d.is_loopback and not d.is_virtual_cable
    ]
    virtual_outs = [d for d in devices if d.is_output and d.is_virtual_cable]
    headphone_outs = [d for d in devices if d.is_output and not d.is_virtual_cable]
    loopbacks = [d for d in devices if d.is_loopback]

    mic = next(
        (d for d in physical_mics if d.is_default_input),
        physical_mics[0] if physical_mics else None,
    )
    vmic = virtual_outs[0] if virtual_outs else None
    hp = next(
        (d for d in headphone_outs if any(k in d.name.lower() for k in _HEADPHONE_KEYWORDS)),
        next(
            (d for d in headphone_outs if d.is_default_output),
            headphone_outs[0] if headphone_outs else None,
        ),
    )
    loop = None
    if loopbacks:
        if hp:
            loop = next(
                (d for d in loopbacks if hp.name.lower().split("(")[0].strip() in d.name.lower()),
                loopbacks[0],
            )
        else:
            loop = loopbacks[0]

    wasapi_available = any(d.backend == AudioBackendKind.WASAPI for d in devices)
    vb_detected = any(
        d.is_virtual_cable and d.backend != AudioBackendKind.VIRTUAL_MOCK for d in devices
    )

    safe, warnings = validate_routing_isolation(mic, vmic, hp, loop)
    if not vb_detected:
        warnings.append(
            "VB-CABLE virtual audio cable was not detected. Install VB-CABLE on Windows so "
            "Zoom, Google Meet, Teams, Upwork, and Fiverr meetings can receive translated English audio."
        )
    if not wasapi_available:
        warnings.append(
            "Windows WASAPI loopback is unavailable in this environment. Install PyAudioWPatch on Windows 10/11 "
            "for native incoming client audio capture."
        )
    if hp and hp.is_bluetooth:
        warnings.append(
            "Bluetooth headset detected. Bluetooth Hands-Free Profile lowers audio quality and adds latency; "
            "wired headphones are recommended for real-time translation."
        )

    return RoutingRecommendation(
        physical_mic_id=mic.id if mic else None,
        virtual_mic_output_id=vmic.id if vmic else None,
        headphones_output_id=hp.id if hp else None,
        loopback_input_id=loop.id if loop else None,
        vb_cable_detected=vb_detected,
        wasapi_available=wasapi_available,
        meeting_app_mic_instruction=(
            f"Set meeting Microphone to: {vmic.name.replace('CABLE Input', 'CABLE Output')}"
            if vmic
            else "Install VB-CABLE, then select 'CABLE Output (VB-Audio Virtual Cable)' as your meeting Microphone."
        ),
        meeting_app_speaker_instruction=(
            f"Set meeting Speaker to: {hp.name}"
            if hp
            else "Select your wired headphones as the meeting Speaker."
        ),
        warnings=warnings,
        isolation_safe=safe,
    )
