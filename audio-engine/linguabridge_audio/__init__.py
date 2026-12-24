"""LinguaBridge AI cross-platform audio engine."""

from .base import AudioBackend, AudioOutputHandle, AudioStreamHandle
from .capture import ManagedCaptureStream, sample_device_level
from .devices import (
    PyAudioWPatchBackend,
    SoundDeviceBackend,
    VirtualMockBackend,
    build_routing_recommendation,
    create_audio_backend,
)
from .dsp import (
    AudioProcessorPipeline,
    AutomaticGainControl,
    NoiseSuppressor,
    VoiceActivityDetector,
    apply_speed,
    compute_level,
    downmix_to_mono,
    float32_to_pcm16,
    generate_test_tone_pcm16,
    pcm16_to_float32,
    resample_linear,
)
from .isolation import FeedbackLoopGuard, validate_routing_isolation
from .jitter_buffer import PCMJitterBuffer
from .playback import ManagedOutputStream, play_test_tone
from .types import (
    AudioBackendKind,
    AudioConfig,
    AudioLevel,
    DeviceInfo,
    DeviceRole,
    HealthStatus,
    RoutingRecommendation,
)

__all__ = [
    "AudioBackend",
    "AudioBackendKind",
    "AudioConfig",
    "AudioLevel",
    "AudioOutputHandle",
    "AudioProcessorPipeline",
    "AudioStreamHandle",
    "AutomaticGainControl",
    "DeviceInfo",
    "DeviceRole",
    "FeedbackLoopGuard",
    "HealthStatus",
    "ManagedCaptureStream",
    "ManagedOutputStream",
    "NoiseSuppressor",
    "PCMJitterBuffer",
    "PyAudioWPatchBackend",
    "RoutingRecommendation",
    "SoundDeviceBackend",
    "VirtualMockBackend",
    "VoiceActivityDetector",
    "apply_speed",
    "build_routing_recommendation",
    "compute_level",
    "create_audio_backend",
    "downmix_to_mono",
    "float32_to_pcm16",
    "generate_test_tone_pcm16",
    "pcm16_to_float32",
    "play_test_tone",
    "resample_linear",
    "sample_device_level",
    "validate_routing_isolation",
]
