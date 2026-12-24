# LinguaBridge AI

Production-oriented, real-time bidirectional **Bangla (বাংলা) ↔ English** AI meeting translator desktop application for Bengali-speaking freelancers working with international clients on **Upwork, Fiverr, Zoom, Google Meet, Microsoft Teams, and Discord**.

> **Important Note:** LinguaBridge AI operates exclusively through your local computer's audio routing system (**VB-CABLE** + **Windows WASAPI loopback**). It does **not** claim official Upwork/Fiverr API integration, bypasses no platform security/recording restrictions, and requires zero software installation by the client.

## Architecture Overview

```text
OUTGOING (You → Client):
  Physical Mic (Bengali)
    → DSP (Resample 16kHz, Noise Suppression, AGC, VAD)
    → Gemini Live API (Isolated Outgoing Session)
    → English Speech (24kHz PCM)
    → VB-CABLE Virtual Microphone ("CABLE Input")
    → Meeting App ("CABLE Output" selected as Mic)

INCOMING (Client → You):
  Meeting App Speaker Output (Client English)
    → Windows WASAPI Loopback Capture (PyAudioWPatch)
    → Feedback Loop Guard + DSP
    → Gemini Live API (Isolated Incoming Session)
    → Bengali Speech (24kHz PCM)
    → Private Wired Headphones (NEVER routed back to mic)
```

## Tech Stack

- **Frontend / Desktop:** React 19, TypeScript, Vite, Tailwind CSS v4, Electron, Zustand, TanStack Query, React Router, Lucide React, Framer Motion
- **Backend:** Python 3.12+, FastAPI, Asyncio, WebSockets, Pydantic v2, SQLAlchemy Async, Alembic, SQLite (local default) / PostgreSQL (Docker/prod), optional Redis, Structlog
- **AI Engine:** Official `google-genai` Python SDK (`v1beta` Gemini Live API with `input_audio_transcription`, `output_audio_transcription`, `context_window_compression`, `session_resumption`, `go_away` handling, and text fallback)
- **Audio Engine:** Modular `linguabridge-audio` package with `PyAudioWPatch` (WASAPI loopback), `sounddevice` fallback, VB-CABLE detection, pure-NumPy DSP, jitter buffer, and feedback-loop isolation

## Project Structure

```text
linguabridge-ai/
├── audio-engine/     # Cross-platform AudioBackend, WASAPI loopback, DSP, isolation guard
├── backend/          # FastAPI API, WebSocket hub, Gemini Live manager, DB, exporters, tests
├── frontend/         # React 19 UI with 11 pages, Bangla/English i18n, onboarding, compact widget
├── desktop/          # Electron shell, Python sidecar manager, tray, global shortcuts, builder
├── docker/           # Backend Dockerfile
├── scripts/          # Windows setup, dev launcher, audio diagnostic CLI
├── docs/             # Architecture, API, VB-CABLE, Gemini, platform guides, privacy, roadmap
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

## Quick Start (Windows 10/11)

1. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` (never placed in frontend/Electron code):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Run the automated setup script:
   ```powershell
   .\scripts\setup_windows.ps1
   ```
3. Start the backend and frontend:
   ```powershell
   .\scripts\dev.ps1
   ```
4. (Optional) Launch the Electron desktop shell:
   ```powershell
   cd desktop
   npm start
   ```
5. Check audio endpoints & VB-CABLE status:
   ```powershell
   python scripts/check_audio_devices.py
   ```

## Privacy & Safety Defaults

- Persistent transcript storage is **disabled by default** (ephemeral RAM-only sessions).
- Background audio recording and raw audio logging are **disabled by default**.
- Voice cloning is **disabled by default** — only supported prebuilt Gemini voices are used.
- Guardrails detect sensitive details (emails, cards, credentials), numeric mismatches (Bengali ↔ English digits), and contract/payment commitments — never auto-agreeing on your behalf.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Windows & VB-CABLE Setup](docs/VB_CABLE_GUIDE.md)
- [Gemini API Setup](docs/GEMINI_SETUP.md)
- [Meeting Platform Guides](docs/PLATFORM_GUIDES.md)
- [Privacy & Consent](docs/PRIVACY_AND_CONSENT.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Manual E2E Testing (Zoom / Meet)](docs/E2E_TESTING.md)
- [Development Roadmap](docs/ROADMAP.md)
