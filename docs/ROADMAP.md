# Development Roadmap

## Completed in v0.1.0
- **Milestone 1 (Foundation):** Monorepo layout, `.env.example`, Docker Compose (PostgreSQL + Redis + Backend), FastAPI core, structured redacting logs, Fernet secret vault, audio device enumeration.
- **Milestone 2 (Outgoing BN → EN):** Physical mic capture, DSP (resample/noise gate/AGC/VAD), isolated Gemini Live outgoing stream, VB-CABLE output routing.
- **Milestone 3 (Incoming EN → BN):** Windows WASAPI loopback (`PyAudioWPatch`), `FeedbackLoopGuard`, isolated Gemini Live incoming stream, private headphone playback.
- **Milestone 4 (Desktop App):** Electron wrapper with secure preload, Python sidecar lifecycle, system tray, global shortcut, floating compact meeting control, desktop notifications.
- **Milestone 5 (Advanced Features):** Custom technical glossary, opt-in meeting history & search, TXT/MD/PDF/DOCX exports, consent-gated AI summaries, voice profiles, speaking styles, numeric/commitment safety guardrails, BN/EN UI i18n, onboarding wizard, all 11 pages.
- **Milestone 6 (Production Readiness):** Automated backend/DSP/guardrail/WebSocket/security tests, GitHub Actions CI, Electron Builder Windows NSIS/portable config, comprehensive documentation.

## Next Recommended Enhancements
- Live end-to-end validation with VB-CABLE on Windows 11 across Zoom, Google Meet, Teams, Upwork, and Fiverr Zoom calls.
- Optional native Linux (PipeWire) and macOS (CoreAudio + BlackHole) `AudioBackend` implementations.
- Real-time acoustic echo canceller (`speexdsp` / WebRTC APM) plugin for open-speaker laptop setups.
- Code signing certificate configuration for Windows installer distribution.
