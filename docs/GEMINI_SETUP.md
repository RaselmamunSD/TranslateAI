# Google Gemini API Setup Guide

1. Visit **Google AI Studio** and create a `GEMINI_API_KEY`.
2. Add the key to `.env` (recommended) OR enter it inside the app under **API & Usage** (encrypted at rest on the local backend).
3. Never commit `.env` or paste your key into frontend files (`VITE_*` variables).
4. Verify model availability in Google AI Studio and configure in `.env` if needed:
   - `GEMINI_LIVE_MODEL=gemini-4-live` (or `gemini-live-1` / `gemini-4-live-translate`)
   - `GEMINI_TEXT_MODEL=gemini-2.5-flash`
   - `GEMINI_TRANSCRIBE_MODEL=gemini-transcribe-live-1`
5. Click **Test Connection** on the **API & Usage** page to verify connectivity and measure baseline round-trip latency.
