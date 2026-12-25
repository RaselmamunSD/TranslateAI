import type {
  AppSettings,
  AudioDevicesResponse,
  CandidateProfile,
  GlossaryTerm,
  InterviewLiveState,
  InterviewSessionSummary,
  InterviewTurn,
  LiveSessionState,
  MeetingSession,
  ResumeParseDraft,
  UsageSummary,
  VoiceOption,
} from "@/types";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; audio_backend: string; components: Record<string, { status: string; message: string }> }>("/api/v1/health"),
  getSettings: () => request<AppSettings>("/api/v1/settings"),
  updateSettings: (payload: Partial<AppSettings>) =>
    request<AppSettings>("/api/v1/settings", { method: "PATCH", body: JSON.stringify(payload) }),
  saveGeminiKey: (api_key: string) =>
    request<AppSettings>("/api/v1/settings/gemini-key", { method: "PUT", body: JSON.stringify({ api_key }) }),
  clearGeminiKey: () =>
    request<AppSettings>("/api/v1/settings/gemini-key", { method: "DELETE" }),

  getAudioDevices: () => request<AudioDevicesResponse>("/api/v1/audio/devices"),
  testAudioDevice: (payload: { device_id: string | null; target: string; duration_sec?: number; frequency_hz?: number }) =>
    request<{ ok: boolean; message: string; signal_detected?: boolean; peak?: number }>("/api/v1/audio/test", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getLiveState: () => request<LiveSessionState>("/api/v1/meetings/state"),
  startMeeting: (payload: {
    title: string;
    platform: string;
    mode: string;
    tone: string;
    user_consent_granted: boolean;
    client_consent_confirmed: boolean;
    store_transcripts: boolean;
  }) => request<LiveSessionState>("/api/v1/meetings/start", { method: "POST", body: JSON.stringify(payload) }),
  stopMeeting: () => request<LiveSessionState>("/api/v1/meetings/stop", { method: "POST" }),
  pauseMeeting: () => request<LiveSessionState>("/api/v1/meetings/pause", { method: "POST" }),
  resumeMeeting: () => request<LiveSessionState>("/api/v1/meetings/resume", { method: "POST" }),
  updateControls: (payload: Partial<{
    mode: string;
    tone: string;
    mute_outgoing_tts: boolean;
    mute_incoming_tts: boolean;
    push_to_talk_active: boolean;
    auto_delivery_enabled: boolean;
  }>) => request<LiveSessionState>("/api/v1/meetings/controls", { method: "PATCH", body: JSON.stringify(payload) }),

  listMeetings: (search?: string, platform?: string) => {
    const qs = new URLSearchParams();
    if (search) qs.set("search", search);
    if (platform && platform !== "all") qs.set("platform", platform);
    return request<MeetingSession[]>(`/api/v1/meetings?${qs.toString()}`);
  },
  getMeeting: (id: string) => request<MeetingSession>(`/api/v1/meetings/${id}`),
  deleteMeeting: (id: string) => request<{ ok: boolean }>(`/api/v1/meetings/${id}`, { method: "DELETE" }),
  deleteAllMeetings: () => request<{ ok: boolean }>("/api/v1/meetings", { method: "DELETE" }),
  generateSummary: (id: string) => request<MeetingSession>(`/api/v1/meetings/${id}/summary`, { method: "POST" }),
  exportMeetingUrl: (id: string, format: "txt" | "md" | "pdf" | "docx") =>
    `${BACKEND_URL}/api/v1/meetings/${id}/export?format=${format}`,

  correctTranscript: (entryId: string, corrected_text: string) =>
    request(`/api/v1/transcripts/${entryId}`, { method: "PATCH", body: JSON.stringify({ corrected_text }) }),

  listGlossary: () => request<GlossaryTerm[]>("/api/v1/glossary"),
  seedGlossary: () => request<GlossaryTerm[]>("/api/v1/glossary/seed", { method: "POST" }),
  createGlossaryTerm: (payload: Omit<GlossaryTerm, "id" | "created_at">) =>
    request<GlossaryTerm>("/api/v1/glossary", { method: "POST", body: JSON.stringify(payload) }),
  deleteGlossaryTerm: (id: string) => request<{ ok: boolean }>(`/api/v1/glossary/${id}`, { method: "DELETE" }),

  getVoices: () => request<VoiceOption[]>("/api/v1/gemini/voices"),
  testGemini: () =>
    request<{ ok: boolean; configured: boolean; latency_ms: number; message: string; live_model: string; text_model: string }>(
      "/api/v1/gemini/test",
      { method: "POST" },
    ),
  translateText: (payload: {
    text: string;
    source_language: string;
    target_language: string;
    tone: string;
    improve_grammar: boolean;
    deliver_tts: boolean;
  }) =>
    request<{
      translated_text: string;
      warnings: string[];
      requires_preview: boolean;
      has_commitment_risk: boolean;
      latency_ms: number;
    }>("/api/v1/gemini/translate-text", { method: "POST", body: JSON.stringify(payload) }),

  getUsage: () => request<UsageSummary>("/api/v1/usage"),
  getConsentLogs: () =>
    request<Array<{ id: string; event_type: string; scope: string; granted: string; details: string; created_at: string }>>(
      "/api/v1/privacy/consent-logs",
    ),
  wipeAllData: () => request<{ ok: boolean; message: string }>("/api/v1/privacy/all-data", { method: "DELETE" }),

  // --- AI Interview Assistant ---
  getInterviewProfile: () => request<CandidateProfile>("/api/v1/interview/profile"),
  saveInterviewProfile: (payload: CandidateProfile) =>
    request<CandidateProfile>("/api/v1/interview/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  uploadResume: async (file: File): Promise<ResumeParseDraft> => {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${BACKEND_URL}/api/v1/interview/profile/upload-resume`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        const err = await res.json();
        detail = err.detail || detail;
      } catch {
        /* ignore */
      }
      throw new Error(detail);
    }
    return res.json() as Promise<ResumeParseDraft>;
  },
  getInterviewState: () => request<InterviewLiveState>("/api/v1/interview/state"),
  startInterview: (payload: {
    title: string;
    interview_type: string;
    target_role: string;
    job_description: string;
    display_mode: string;
    answer_length: string;
    tone: string;
    context_window_size: number;
    is_mock_interview: boolean;
    ai_answers_enabled: boolean;
    user_consent_granted: boolean;
    store_transcripts: boolean;
  }) =>
    request<InterviewLiveState>("/api/v1/interview/sessions/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  stopInterview: () => request<InterviewLiveState>("/api/v1/interview/sessions/stop", { method: "POST" }),
  pauseInterview: () => request<InterviewLiveState>("/api/v1/interview/sessions/pause", { method: "POST" }),
  resumeInterview: () => request<InterviewLiveState>("/api/v1/interview/sessions/resume", { method: "POST" }),
  updateInterviewControls: (payload: Partial<{
    display_mode: string;
    answer_length: string;
    tone: string;
    detection_paused: boolean;
    ai_answers_enabled: boolean;
    context_window_size: number;
  }>) =>
    request<InterviewLiveState>("/api/v1/interview/sessions/controls", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  submitManualQuestion: (question: string) =>
    request<InterviewTurn>("/api/v1/interview/questions/manual", {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  cancelInterviewAnswer: () =>
    request<{ ok: boolean }>("/api/v1/interview/answers/cancel", { method: "POST" }),
  transformInterviewAnswer: (payload: {
    action: "regenerate" | "shorten" | "expand" | "simplify" | "explain_bn";
    question: string;
    current_answer: string;
    tone?: string;
  }) =>
    request<{ action: string; result: string; latency_ms: number }>(
      "/api/v1/interview/answers/transform",
      { method: "POST", body: JSON.stringify(payload) },
    ),
  mockNextQuestion: (payload: {
    interview_type: string;
    target_role: string;
    job_description: string;
    previous_questions: string[];
    difficulty: "junior" | "intermediate" | "senior";
  }) =>
    request<{ question: string; question_bengali: string; topic: string; is_follow_up: boolean }>(
      "/api/v1/interview/mock/next-question",
      { method: "POST", body: JSON.stringify(payload) },
    ),
  mockEvaluate: (payload: {
    question: string;
    candidate_answer: string;
    interview_type: string;
    target_role: string;
  }) =>
    request<{
      score: number;
      grammar_feedback: string;
      technical_accuracy: string;
      better_answer_english: string;
      feedback_bengali: string;
      follow_up_question: string;
    }>("/api/v1/interview/mock/evaluate", { method: "POST", body: JSON.stringify(payload) }),
  mockSummary: (payload: {
    interview_type: string;
    target_role: string;
    qa_pairs: Array<{ question: string; answer: string }>;
  }) =>
    request<{
      overall_score: number;
      summary: string;
      summary_bengali: string;
      strengths: string[];
      areas_to_improve: string[];
      recommended_next_steps: string[];
    }>("/api/v1/interview/mock/summary", { method: "POST", body: JSON.stringify(payload) }),
  listInterviewSessions: () => request<InterviewSessionSummary[]>("/api/v1/interview/sessions"),
  deleteInterviewSession: (id: string) =>
    request<{ ok: boolean }>(`/api/v1/interview/sessions/${id}`, { method: "DELETE" }),
  deleteAllInterviewSessions: () =>
    request<{ ok: boolean }>("/api/v1/interview/sessions", { method: "DELETE" }),
};
