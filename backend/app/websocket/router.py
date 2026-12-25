"""WebSocket endpoint `/ws/live` for real-time meeting controls and streaming events."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import get_logger

logger = get_logger("linguabridge.ws.router")
router = APIRouter()


@router.websocket("/ws/live")
async def live_websocket(websocket: WebSocket) -> None:
    app_state = websocket.app.state
    ws_manager = app_state.ws_manager
    orchestrator = app_state.orchestrator
    settings = app_state.settings

    # Optional token check for non-loopback deployments
    if settings.local_api_auth_token:
        token = websocket.query_params.get("token", "")
        if token != settings.local_api_auth_token:
            await websocket.close(code=1008)
            return

    await ws_manager.connect(websocket)
    try:
        # Send immediate initial state snapshot
        await websocket.send_json(
            {
                "type": "session_state",
                "data": orchestrator.get_state().model_dump(),
            }
        )
        await websocket.send_json(
            {
                "type": "interview_state",
                "data": app_state.interview_manager.get_state().model_dump(),
            }
        )
        await websocket.send_json(
            {
                "type": "health_snapshot",
                "data": app_state.recovery.snapshot(),
            }
        )

        while True:
            raw = await websocket.receive_text()
            try:
                msg: dict[str, Any] = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON message"})
                continue

            action = msg.get("action")
            if action == "ping":
                await websocket.send_json({"type": "pong"})
            elif action == "pause":
                await orchestrator.pause()
            elif action == "resume":
                await orchestrator.resume()
            elif action == "stop":
                await orchestrator.stop_meeting()
            elif action == "ptt":
                await orchestrator.update_controls(
                    push_to_talk_active=bool(msg.get("active", False))
                )
            elif action == "mute_outgoing":
                await orchestrator.update_controls(mute_outgoing_tts=bool(msg.get("muted", False)))
            elif action == "mute_incoming":
                await orchestrator.update_controls(mute_incoming_tts=bool(msg.get("muted", False)))
            elif action == "approve_preview":
                await orchestrator.deliver_approved_preview(str(msg.get("text", "")))
            elif action == "reject_preview":
                await orchestrator.reject_preview()
            elif action == "set_mode":
                await orchestrator.update_controls(mode=str(msg.get("mode", "bidirectional")))
            elif action == "set_tone":
                await orchestrator.update_controls(tone=str(msg.get("tone", "professional")))
            elif action == "interview_pause":
                await app_state.interview_manager.pause_detection()
            elif action == "interview_resume":
                await app_state.interview_manager.resume_detection()
            elif action == "interview_stop":
                await app_state.interview_manager.stop_session()
            elif action == "interview_cancel_answer":
                await app_state.interview_manager.cancel_generation()
            elif action == "interview_manual_question":
                await app_state.interview_manager.submit_manual_question(
                    str(msg.get("question", ""))
                )
            else:
                await websocket.send_json({"type": "error", "message": f"Unknown action: {action}"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket closed with exception", error=str(exc))
    finally:
        await ws_manager.disconnect(websocket)
