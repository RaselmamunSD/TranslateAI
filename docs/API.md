# API Reference

Interactive OpenAPI docs are available at `http://127.0.0.1:8765/docs` when the backend is running.

## Health
- `GET /api/v1/health` — Subsystem status, audio backend, Redis & WebSocket stats.
- `GET /api/v1/health/live` — Lightweight liveness probe.

## Audio Devices
- `GET /api/v1/audio/devices` — Enumerates inputs, outputs, WASAPI loopbacks, VB-CABLE status, and routing recommendations.
- `POST /api/v1/audio/test` — Samples mic/loopback level or plays a chime tone to virtual mic / headphones.

## Meetings & Live Controls
- `GET /api/v1/meetings/state` — Current live session state, latency, duration, and isolation stats.
- `POST /api/v1/meetings/start` — Starts real-time translation (enforces `user_consent_granted=true`).
- `POST /api/v1/meetings/stop` — Stops streams cleanly and finalizes session if storage enabled.
- `POST /api/v1/meetings/pause` / `POST /api/v1/meetings/resume`
- `PATCH /api/v1/meetings/controls` — Updates mode, tone, outgoing/incoming mute, PTT, auto-delivery.
- `GET /api/v1/meetings` / `GET /api/v1/meetings/{id}` / `DELETE /api/v1/meetings/{id}` / `DELETE /api/v1/meetings`
- `POST /api/v1/meetings/{id}/summary` — Consent-gated Gemini summary, action items & tech terms extraction.
- `GET /api/v1/meetings/{id}/export?format=txt|md|pdf|docx`

## Glossary, Settings, Gemini, Usage & Privacy
- `GET/POST /api/v1/glossary`, `POST /api/v1/glossary/seed`, `PATCH/DELETE /api/v1/glossary/{id}`
- `GET/PATCH /api/v1/settings`, `PUT/DELETE /api/v1/settings/gemini-key` (masked only)
- `GET /api/v1/gemini/voices`, `POST /api/v1/gemini/test`, `POST /api/v1/gemini/translate-text`
- `GET /api/v1/usage`
- `GET /api/v1/privacy/consent-logs`, `POST /api/v1/privacy/consent`, `DELETE /api/v1/privacy/all-data`

## WebSocket
- `WS /ws/live` — Streams `session_state`, `transcript`, `audio_level`, `service_status`, `usage_update`, `health_snapshot`.
- Accepts actions: `ping`, `pause`, `resume`, `stop`, `ptt`, `mute_outgoing`, `mute_incoming`, `approve_preview`, `reject_preview`, `set_mode`, `set_tone`.
