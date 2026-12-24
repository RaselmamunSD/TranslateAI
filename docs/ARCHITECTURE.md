# Architecture

LinguaBridge AI uses a strict multi-process, isolated-stream architecture designed for low latency and zero feedback loops:

1. **Cross-Platform Audio Engine (`audio-engine/linguabridge_audio/`)**
   - `AudioBackend` abstract interface supports Windows (`PyAudioWPatch` WASAPI loopback), PortAudio (`sounddevice`), and future Linux (PipeWire/PulseAudio) or macOS (CoreAudio/BlackHole) backends.
   - `AudioProcessorPipeline` converts device-native PCM to 16 kHz mono PCM16, applying adaptive noise suppression, AGC with soft tanh limiting, and hybrid VAD.
   - `FeedbackLoopGuard` gates loopback energy during active Bengali headphone playback and deduplicates repeated transcripts.
   - `PCMJitterBuffer` smooths 24 kHz Gemini audio output with instant flush for cancellation.

2. **Backend Orchestrator (`backend/app/`)**
   - `GeminiLiveSessionManager` opens two **separate** `client.aio.live.connect()` sessions (`v1beta`): one for BN → EN (outgoing), one for EN → BN (incoming).
   - Handles `input_audio_transcription`, `output_audio_transcription`, `context_window_compression`, `session_resumption`, and `go_away` rotation with exponential backoff.
   - `TranslationOrchestrator` routes mic PCM → outgoing session → VB-CABLE, and loopback PCM → incoming session → private headphones.
   - Safety guardrails (`guardrails.py`) check Bengali/English digits, sensitive identifiers, and commitment wording before delivering sensitive messages.
   - Optional SQLite (desktop default) or PostgreSQL (Docker/production) persistence via async SQLAlchemy + Alembic migrations, plus optional Redis cache.

3. **Frontend & Desktop (`frontend/`, `desktop/`)**
   - React 19 UI connects over REST + `/ws/live` WebSocket to the local backend.
   - Electron wraps the app with `contextIsolation: true`, `nodeIntegration: false`, system tray controls, global shortcut (`Ctrl+Shift+L`), and automatic Python backend sidecar management.
   - **Zero secrets** (no `GEMINI_API_KEY`) ever enter React or Electron renderer bundles.
