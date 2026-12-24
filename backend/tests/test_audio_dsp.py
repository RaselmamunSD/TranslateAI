"""Tests for DSP resampling, AGC, noise suppression, jitter buffer, and loop isolation."""

from __future__ import annotations

import numpy as np
from linguabridge_audio import (
    AudioProcessorPipeline,
    DeviceInfo,
    FeedbackLoopGuard,
    PCMJitterBuffer,
    apply_speed,
    downmix_to_mono,
    float32_to_pcm16,
    generate_test_tone_pcm16,
    pcm16_to_float32,
    resample_linear,
    validate_routing_isolation,
)


def test_resample_48k_to_16k_and_back() -> None:
    t = np.linspace(0, 0.1, 4800, endpoint=False, dtype=np.float32)
    sig = np.sin(2 * np.pi * 440 * t)
    down = resample_linear(sig, 48000, 16000)
    assert abs(down.size - 1600) <= 2
    up = resample_linear(down, 16000, 24000)
    assert abs(up.size - 2400) <= 2


def test_downmix_stereo_to_mono() -> None:
    stereo = np.array([1.0, -1.0, 0.5, 0.5], dtype=np.float32)
    mono = downmix_to_mono(stereo, 2)
    assert np.allclose(mono, np.array([0.0, 0.5], dtype=np.float32))


def test_speed_adjustment_clamped() -> None:
    sig = np.sin(np.linspace(0, 10, 1000, dtype=np.float32))
    faster = apply_speed(sig, 1.25)
    assert faster.size < sig.size
    clamped = apply_speed(sig, 5.0)
    assert abs(clamped.size - int(round(1000 / 1.5))) <= 2


def test_audio_pipeline_processing() -> None:
    tone = generate_test_tone_pcm16(
        frequency_hz=440, duration_sec=0.04, sample_rate=48000, amplitude=0.3
    )
    pipeline = AudioProcessorPipeline(
        target_sample_rate=16000, enable_noise_suppression=True, enable_agc=True
    )
    out_pcm, level = pipeline.process_input_pcm(
        tone, src_sample_rate=48000, src_channels=1, channel="mic"
    )
    assert len(out_pcm) > 0
    assert level.rms > 0.0
    assert level.channel == "mic"


def test_jitter_buffer_prime_pop_flush() -> None:
    jb = PCMJitterBuffer(sample_rate=24000, target_ms=10, max_ms=200)
    chunk = b"\x01\x00" * 300  # 600 bytes > 480 bytes (10ms)
    jb.push(chunk)
    out = jb.pop(200)
    assert len(out) == 200
    removed = jb.flush()
    assert removed == 400
    assert jb.buffered_bytes == 0


def test_feedback_loop_guard_gates_self_tts() -> None:
    guard = FeedbackLoopGuard(hangover_sec=0.6)
    tts_tone = generate_test_tone_pcm16(440, 0.04, 24000, amplitude=0.2)
    guard.notify_incoming_tts_playback(tts_tone)
    # Loopback recaptures same-level audio immediately -> MUST gate
    assert guard.should_gate_loopback_frame(tts_tone, same_endpoint=True) is True
    # Separate endpoint should NOT be gated
    assert guard.should_gate_loopback_frame(tts_tone, same_endpoint=False) is False
    # Duplicate transcript suppression
    assert guard.is_duplicate_transcript("Hello from London client") is False
    assert guard.is_duplicate_transcript("hello from london client") is True


def test_routing_isolation_validator() -> None:
    vmic = DeviceInfo(
        id="vb1",
        index=1,
        name="CABLE Input (VB-Audio Virtual Cable)",
        host_api="WASAPI",
        max_input_channels=0,
        max_output_channels=2,
        default_sample_rate=48000,
        is_virtual_cable=True,
    )
    hp_same = vmic
    safe, warnings = validate_routing_isolation(None, vmic, hp_same, None)
    assert safe is False
    assert len(warnings) >= 1
    pcm = float32_to_pcm16(np.array([0.0, 0.5, -0.5], dtype=np.float32))
    roundtrip = pcm16_to_float32(pcm)
    assert roundtrip.size == 3
