"""WebSocket streaming & control command tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_websocket_connect_ping_and_controls(app_instance) -> None:
    with TestClient(app_instance) as tc, tc.websocket_connect("/ws/live") as ws:
        initial = ws.receive_json()
        assert initial["type"] == "session_state"
        iv_state = ws.receive_json()
        assert iv_state["type"] == "interview_state"
        health = ws.receive_json()
        assert health["type"] == "health_snapshot"

        ws.send_json({"action": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"

        ws.send_json({"action": "mute_outgoing", "muted": True})
        updated = ws.receive_json()
        assert updated["type"] == "session_state"
        assert updated["data"]["mute_outgoing_tts"] is True
