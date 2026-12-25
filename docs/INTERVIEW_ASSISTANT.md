# AI Interview Assistant

Integrated module inside **LinguaBridge AI** for interview preparation and transparent, permitted assisted sessions.

## Key Principles
- **Receive-Only Live Audio:** Captures interviewer speech via existing Windows WASAPI loopback. It **never** opens an output stream to VB-CABLE and **never** auto-speaks answers into a meeting.
- **No Deception:** No hidden recording, no screen-share hiding, no deceptive overlays.
- **Grounded Answers Only:** Personalized answers draw solely from your verified **Candidate Interview Profile** (editable + PDF/DOCX/TXT resume import with review before saving). Never invents employers, years of experience, certifications, projects, or salaries.
- **Privacy Defaults:** Consent required before audio capture; persistent interview history is OFF by default; API keys stay strictly server-side.

## Architecture
- **Models (`backend/app/models/interview.py`):** `CandidateProfile`, `InterviewSession`, `InterviewTurn` (migration `0002_interview_assistant`).
- **Services (`backend/app/services/interview/`):**
  1. `InterviewAudioService` — receive-only loopback (live) or mic (mock practice).
  2. `InterviewTranscriptionService` — Gemini Live API (`v1beta`) streaming STT (`response_modalities=["TEXT"]`).
  3. `QuestionDetectionService` — complete/follow-up/long technical question detection, chatter filtering, incomplete buffering, and SHA-256 deduplication.
  4. `InterviewContextService` — configurable conversation memory window and profile consistency checker.
  5. `InterviewAnswerService` — streaming `client.aio.models.generate_content_stream`, instant task cancellation, metadata extraction (Bengali translation, explanation, keywords, follow-ups, STAR breakdown), answer transforms, and mock interview evaluation.
  6. `CandidateProfileService` — profile CRUD + minimal-necessary prompt projection.
  7. `ResumeParserService` — PDF (`pypdf`), DOCX (`python-docx`), and TXT parsing with Gemini JSON extraction + heuristic fallback.
  8. `InterviewSessionManager` — lifecycle orchestration & WebSocket event streaming (`interview_state`, `interview_transcript`, `interview_question`, `interview_answer_chunk`, `interview_answer_meta`, `interview_answer_done`, `interview_answer_cancelled`, `interview_error`).
- **Frontend Pages (`frontend/src/pages/`):**
  - `/interview` — Live Interview Dashboard (Quick, Learning, Technical, STAR modes; manual controls; keyboard shortcuts `Ctrl+Shift+C`, `Ctrl+Shift+R`, `Ctrl+Shift+Space`; visible compact floating card).
  - `/interview-profile` — Candidate Profile editor + resume upload & review.
  - `/mock-interview` — Unassisted mock practice with AI evaluation, Bengali feedback, follow-ups, and performance summary.
