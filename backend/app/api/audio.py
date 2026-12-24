"""Audio device enumeration, VB-CABLE detection, and test tone/capture endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas import AudioDevicesResponse, AudioTestRequest, AudioTestResponse

router = APIRouter(prefix="/api/v1/audio", tags=["Audio Devices"])


@router.get("/devices", response_model=AudioDevicesResponse)
async def list_audio_devices(request: Request) -> AudioDevicesResponse:
    dm = request.app.state.device_manager
    devices, rec = dm.get_devices_and_recommendation()
    return AudioDevicesResponse(
        devices=[d.to_dict() for d in devices],  # type: ignore[arg-type]
        recommendation=rec.to_dict(),  # type: ignore[arg-type]
        backend_name=dm.backend.kind.value,
    )


@router.post("/test", response_model=AudioTestResponse)
async def test_audio_device(payload: AudioTestRequest, request: Request) -> AudioTestResponse:
    dm = request.app.state.device_manager
    try:
        if payload.target in ("mic", "loopback"):
            res = await dm.test_capture(
                payload.device_id,
                is_loopback=(payload.target == "loopback"),
                duration_sec=payload.duration_sec,
            )
            detected = bool(res.get("signal_detected", False))
            return AudioTestResponse(
                ok=True,
                target=payload.target,
                device_id=payload.device_id,
                signal_detected=detected,
                peak=float(res.get("peak", 0.0)),  # type: ignore[arg-type]
                avg_rms=float(res.get("avg_rms", 0.0)),  # type: ignore[arg-type]
                message=(
                    "Audio signal detected successfully!"
                    if detected
                    else "Stream opened cleanly. No loud signal detected — try speaking or playing audio."
                ),
            )
        # Playback test tone (virtual mic or private headphones)
        dm.test_playback(payload.device_id, frequency_hz=payload.frequency_hz)
        return AudioTestResponse(
            ok=True,
            target=payload.target,
            device_id=payload.device_id,
            message=(
                "Test tone sent to Virtual Microphone (check meeting app mic meter)."
                if payload.target == "virtual_mic"
                else "Test chime played through selected headphones."
            ),
        )
    except Exception as exc:
        return AudioTestResponse(
            ok=False,
            target=payload.target,
            device_id=payload.device_id,
            message=f"Audio device test failed: {exc}",
        )
