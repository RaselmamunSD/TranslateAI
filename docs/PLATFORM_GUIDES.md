# Platform Setup, Privacy, E2E Testing & Troubleshooting

## Meeting Platforms
All platforms use the same local audio routing configuration — no plugins or client downloads required:
- **Upwork Built-in / Upwork Zoom / Fiverr Zoom / Standard Zoom / Google Meet / Microsoft Teams / Discord**
- **Meeting Microphone:** `CABLE Output (VB-Audio Virtual Cable)`
- **Meeting Speaker:** Your wired headphones
- Disable aggressive noise suppression / auto mic gain inside the meeting app so translated Gemini English voice remains natural.

> Do not claim Upwork or Fiverr compatibility as verified until tested in live or equivalent test meetings.

## Privacy & Consent
- Persistent transcript storage and audio recording are **disabled by default**.
- Always disclose AI translation when appropriate and obtain client consent before saving transcripts or generating AI summaries.
- Use **Privacy & Security → Erase All Data** to wipe all local records immediately.

## Manual E2E Testing Checklist (Zoom & Google Meet)
1. Start LinguaBridge AI and verify `Isolation Safe` on **Audio Devices**.
2. Join a test Zoom or Google Meet call from a second device/browser.
3. Set PC meeting mic to `CABLE Output` and speaker to wired headphones.
4. Speak a mixed Bengali-English technical sentence (e.g., *"আমরা FastAPI এবং PostgreSQL দিয়ে ৭ দিনে ডেলিভারি দেব"*). Confirm the second device hears natural English preserving `FastAPI`, `PostgreSQL`, and `7 days`.
5. Speak English from the second device. Confirm Bengali translation plays privately in your headphones and **does not** loop back into the second device.
6. Test **Pause**, **Mute Outgoing**, **Mute Incoming**, and **Stop Meeting**.
