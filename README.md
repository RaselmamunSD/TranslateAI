# LinguaBridge AI

Production-oriented, real-time bidirectional **Bangla (বাংলা) ↔ English** AI meeting translator and **AI Interview Assistant** desktop application for Bengali-speaking freelancers working with international clients on **Upwork, Fiverr, Zoom, Google Meet, Microsoft Teams, and Discord**.

> **Important Note:** LinguaBridge AI operates exclusively through your local computer's audio routing system (**VB-CABLE** + **Windows WASAPI loopback**). It does **not** claim official Upwork/Fiverr API integration, bypasses no platform security/recording restrictions, and requires zero software installation by the client.

---

## Core Modules

### 1. Real-Time Bidirectional Meeting Translator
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

### 2. AI Interview Assistant (Receive-Only)
- Real-time interviewer speech recognition via Gemini Live API (`response_modalities=["TEXT"]`).
- Automatic question detection, follow-up tracking, chatter filtering, incomplete-fragment buffering, and duplicate prevention.
- Streaming English answers grounded **strictly** in your editable **Candidate Profile** & uploaded resume (`PDF`, `DOCX`, `TXT` with review before save) — never fabricates experience.
- 4 Display Modes (**Quick Answer**, **Learning BN+EN**, **Technical**, **STAR Method**), 3 lengths (**Short**, **Medium**, **Detailed**), and dedicated **Mock Interview Practice** mode.
- **Never** auto-speaks answers into the meeting.

---

## Tech Stack

- **Frontend / Desktop:** React 19, TypeScript, Vite, Tailwind CSS v4, Electron, Zustand, TanStack Query, React Router, Lucide React, Framer Motion
- **Backend:** Python 3.12+, FastAPI, Asyncio, WebSockets, Pydantic v2, SQLAlchemy Async (`sqlalchemy[asyncio]`), Alembic, SQLite (local default) / PostgreSQL (Docker/prod), optional Redis, Structlog
- **AI Engine:** Official `google-genai` Python SDK (`v1beta` Gemini Live API + `generate_content_stream` for streaming answers and text fallback)
- **Audio Engine:** Modular `linguabridge-audio` package with `PyAudioWPatch` (WASAPI loopback), `sounddevice` fallback, VB-CABLE detection, pure-NumPy DSP, jitter buffer, and feedback-loop isolation

---

## Project Structure

```text
TranslateAI/
├── audio-engine/     # Cross-platform AudioBackend, WASAPI loopback, DSP, isolation guard
├── backend/          # FastAPI API, WebSocket hub, Gemini Live & Interview services, Alembic, tests
├── frontend/         # React 19 UI (14 pages: 11 translator + 3 interview assistant), EN/BN i18n
├── desktop/          # Electron shell, Python sidecar manager, tray, global shortcuts, builder
├── docker/           # Backend Dockerfile
├── scripts/          # Windows setup, dev launcher, audio diagnostic CLI
├── docs/             # Architecture, API, VB-CABLE, Gemini, platform guides, interview docs, roadmap
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

---

## Prerequisites

| Requirement | Recommended Version | Notes |
| --- | --- | --- |
| **OS** | Windows 10 / 11 (64-bit) | Primary target for WASAPI loopback & VB-CABLE |
| **Python** | **3.12 or 3.13** (3.14 supported with `sounddevice`) | Use 3.12/3.13 for pre-built `PyAudioWPatch` wheels |
| **Node.js** | 20+ (LTS) or 22+ | Required for `frontend/` and `desktop/` |
| **VB-CABLE** | Latest Virtual Audio Cable | Needed so meeting apps receive translated English audio |
| **Gemini API Key** | Google AI Studio key | Stored server-side only (never in React/Electron) |
| **Docker** *(optional)* | Docker Desktop | Only needed if running PostgreSQL + Redis + Backend via Compose |

---

## Complete Project Setup (Windows 10/11)

### Step 1 — Clone the Repository
```powershell
git clone https://github.com/RaselmamunSD/TranslateAI.git
cd TranslateAI
```

### Step 2 — Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Open `.env` and configure at minimum:
```env
GEMINI_API_KEY=your_google_ai_studio_api_key_here

# Configurable Gemini models (verify availability in your Google AI Studio account)
GEMINI_LIVE_MODEL=gemini-4-live
GEMINI_TRANSLATE_LIVE_MODEL=gemini-4-live-translate
GEMINI_TEXT_MODEL=gemini-2.5-flash
GEMINI_TRANSCRIBE_MODEL=gemini-transcribe-live-1
GEMINI_DEFAULT_VOICE=Kore

# Optional: generate a Fernet key for encrypting API keys stored in the local DB
# python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
SECRET_ENCRYPTION_KEY=
```
> **Security:** Never put `GEMINI_API_KEY` in `frontend/` or any `VITE_*` variable, and never commit `.env`. You can also enter and test your key securely from the app's **API & Usage** page.

### Step 3 — Option A: Automated Setup Script
```powershell
.\scripts\setup_windows.ps1
```

### Step 3 — Option B: Manual Step-by-Step Setup

#### 3.1 Python Virtual Environment, Audio Engine & Backend
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -e .\audio-engine
pip install -r .\backend\requirements.txt

# Windows audio libraries (PyAudioWPatch provides native WASAPI loopback)
pip install PyAudioWPatch sounddevice
```

#### 3.2 Run Database Migrations *(optional — tables auto-create on startup)*
```powershell
Set-Location backend
alembic upgrade head
Set-Location ..
```

#### 3.3 Frontend Dependencies
```powershell
Set-Location frontend
npm install
Set-Location ..
```

#### 3.4 Electron Desktop Dependencies *(optional)*
```powershell
Set-Location desktop
npm install
Set-Location ..
```

---

## Running the Application

### Option 1 — Quick Dev Launch (Backend + Frontend)
```powershell
.\scripts\dev.ps1
```
- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API:** `http://127.0.0.1:8765`
- **Interactive API Docs (Swagger):** `http://127.0.0.1:8765/docs`
- **Health Check:** `http://127.0.0.1:8765/api/v1/health`

### Option 2 — Run Backend & Frontend Manually (2 Terminals)

Terminal 1 (FastAPI backend):
```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
```

Terminal 2 (React Vite frontend):
```powershell
Set-Location frontend
npm run dev
```

### Option 3 — Launch Electron Desktop App
```powershell
Set-Location desktop
npm start
```
Electron automatically starts/connects to the Python backend sidecar, adds a system tray menu, and registers `Ctrl+Shift+L` to toggle the window.

### Option 4 — Docker Compose (PostgreSQL + Redis + Backend)
> Note: Docker runs in headless audio mode (`AUDIO_ALLOW_SYSTEM_MOCK_FALLBACK=true`), suited for backend API/database hosting and testing.

```powershell
# 1. Update DATABASE_URL and REDIS_URL in .env if needed
# 2. Build and start services
docker compose up --build
```

---

## Windows Audio & VB-CABLE Setup

1. Download **VB-CABLE** from `https://vb-audio.com/Cable/` and extract the ZIP.
2. Right-click `VBCABLE_Setup_x64.exe` → **Run as administrator** → **Install Driver** → **Reboot Windows**.
3. Run the audio diagnostic script:
   ```powershell
   python scripts/check_audio_devices.py
   ```
4. In **LinguaBridge AI → Audio Devices**:
   - **Physical Microphone:** Your real headset/desk mic.
   - **Virtual Microphone Output:** `CABLE Input (VB-Audio Virtual Cable)`.
   - **Incoming Loopback:** Loopback matching your headphones.
   - **Private Headphones Output:** Your wired headphones.
   - Confirm the signal flow diagram displays **Isolation Safe**.
5. Inside **Zoom / Google Meet / Microsoft Teams / Upwork / Fiverr Zoom / Discord**:
   - **Microphone:** `CABLE Output (VB-Audio Virtual Cable)`
   - **Speaker:** Your wired headphones *(never `CABLE Input`)*
   - Disable aggressive noise suppression / auto mic gain in the meeting app for cleanest translated speech.

See [VB_CABLE_GUIDE.md](docs/VB_CABLE_GUIDE.md) and [PLATFORM_GUIDES.md](docs/PLATFORM_GUIDES.md) for full details.

---

## Building Windows Desktop Installer (Electron Builder)

```powershell
# Build frontend production bundle first
Set-Location frontend
npm run build

# Package Windows NSIS installer or portable EXE
Set-Location ..\desktop
npm run dist:win        # NSIS installer + portable
# or
npm run dist:portable   # Portable .exe only
```
Outputs are written to `desktop/release/`.

---

## Testing, Linting & Type Checking

### Backend & Audio Engine
```powershell
Set-Location backend
ruff check --config pyproject.toml app tests ..\audio-engine\linguabridge_audio
black --config pyproject.toml --check app tests ..\audio-engine\linguabridge_audio
mypy app
pytest -q
```

### Frontend
```powershell
Set-Location frontend
npm run typecheck
npm run build
```

### Desktop
```powershell
Set-Location desktop
npm run typecheck
npm run build
```

---

## Keyboard Shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl + Shift + L` | Show / hide Electron desktop window |
| `Ctrl + Shift + M` | Mute / unmute outgoing English voice (Translator) |
| `Ctrl + Shift + P` | Pause / resume live translation |
| `Hold Space` | Push-to-talk (when Push-to-Talk mode is enabled) |
| `Ctrl + Shift + C` | Copy active suggested English answer (Interview Assistant) |
| `Ctrl + Shift + R` | Regenerate answer (Interview Assistant) |
| `Ctrl + Shift + Space` | Pause / resume question detection (Interview Assistant) |

---

## Common Troubleshooting

- **Client can't hear translated English:** Confirm VB-CABLE is installed, LinguaBridge **Virtual Mic Output** is `CABLE Input`, and meeting app **Microphone** is `CABLE Output`. Use **Test Tone** on the Audio Devices page.
- **Echo / repeated translation:** Make sure **Physical Mic** is not `CABLE Output` and **Loopback** is not `CABLE Input`. Keep **Echo & Feedback Loop Guard** enabled.
- **No WASAPI loopback detected:** Install `PyAudioWPatch` using Python 3.12 or 3.13 (pre-built Windows wheels).
- **Gemini connection error:** Verify `GEMINI_API_KEY` and model names in `.env` or click **Test Connection** on **API & Usage**.
- **Backend shows Offline:** Ensure Uvicorn is running on `http://127.0.0.1:8765`.
- **SQLAlchemy `greenlet` error on Linux/CI:** Install `sqlalchemy[asyncio]` via `pip install -r backend/requirements.txt`.

---

## Privacy & Safety Defaults

- Persistent meeting transcript storage and interview history are **disabled by default** (ephemeral RAM-only sessions).
- Background audio recording and raw audio logging are **disabled by default**.
- Voice cloning is **disabled by default** — only supported prebuilt Gemini voices are used.
- Meeting translator guardrails detect sensitive info, numeric mismatches (Bengali ↔ English digits), and contract/payment commitments — never auto-agreeing on your behalf.
- AI Interview Assistant is **receive-only**, clearly labeled when active, uses zero screen-share hiding or deceptive overlays, and grounds answers strictly in your verified profile.

---

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Windows & VB-CABLE Setup](docs/VB_CABLE_GUIDE.md)
- [Gemini API Setup](docs/GEMINI_SETUP.md)
- [Meeting Platform Guides & Manual E2E Testing](docs/PLATFORM_GUIDES.md)
- [AI Interview Assistant Guide](docs/INTERVIEW_ASSISTANT.md)
- [Development Roadmap](docs/ROADMAP.md)
