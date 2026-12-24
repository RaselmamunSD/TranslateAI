"""Manages isolated virtual mic (outgoing EN) and private headphone (incoming BN) outputs."""

from __future__ import annotations

from linguabridge_audio import AudioBackend, AudioLevel, ManagedOutputStream


class AudioOutputService:
    """Strictly separates translated client audio from private user audio."""

    def __init__(self, backend: AudioBackend) -> None:
        self.backend = backend
        self._outgoing: ManagedOutputStream | None = None  # VB-CABLE Virtual Mic
        self._incoming: ManagedOutputStream | None = None  # Private Headphones

    def start(
        self,
        *,
        virtual_mic_id: str | None,
        headphones_id: str | None,
        outgoing_gain: float = 1.0,
        incoming_gain: float = 1.0,
        speech_speed: float = 1.0,
        enable_outgoing: bool = True,
        enable_incoming: bool = True,
    ) -> None:
        self.stop()
        if enable_outgoing:
            self._outgoing = ManagedOutputStream(
                backend=self.backend,
                channel="outgoing_tts",
                device_id=virtual_mic_id,
                gain=outgoing_gain,
                speech_speed=speech_speed,
            )
            self._outgoing.start()
        if enable_incoming:
            self._incoming = ManagedOutputStream(
                backend=self.backend,
                channel="incoming_tts",
                device_id=headphones_id,
                gain=incoming_gain,
                speech_speed=speech_speed,
            )
            self._incoming.start()

    def play_outgoing_en(self, pcm24k: bytes) -> AudioLevel:
        if not self._outgoing:
            return AudioLevel(
                channel="outgoing_tts", rms=0.0, peak=0.0, dbfs=-96.0, is_speech=False
            )
        return self._outgoing.write_pcm24k(pcm24k)

    def play_incoming_bn(self, pcm24k: bytes) -> AudioLevel:
        if not self._incoming:
            return AudioLevel(
                channel="incoming_tts", rms=0.0, peak=0.0, dbfs=-96.0, is_speech=False
            )
        return self._incoming.write_pcm24k(pcm24k)

    def set_mute_outgoing(self, muted: bool) -> None:
        if self._outgoing:
            self._outgoing.set_muted(muted)

    def set_mute_incoming(self, muted: bool) -> None:
        if self._incoming:
            self._incoming.set_muted(muted)

    def set_gains(self, outgoing_gain: float, incoming_gain: float) -> None:
        if self._outgoing:
            self._outgoing.set_gain(outgoing_gain)
        if self._incoming:
            self._incoming.set_gain(incoming_gain)

    def set_speed(self, speed: float) -> None:
        if self._outgoing:
            self._outgoing.set_speed(speed)
        if self._incoming:
            self._incoming.set_speed(speed)

    def stop(self) -> None:
        if self._outgoing:
            self._outgoing.stop()
            self._outgoing = None
        if self._incoming:
            self._incoming.stop()
            self._incoming = None
