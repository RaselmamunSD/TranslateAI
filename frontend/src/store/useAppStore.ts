import { create } from "zustand";
import type {
  AudioLevelSample,
  InterviewLiveState,
  InterviewTurn,
  LiveSessionState,
  TranscriptItem,
} from "@/types";
import type { UiLanguage } from "@/i18n";

export interface ToastNotice {
  id: string;
  kind: "success" | "warning" | "error" | "info";
  message: string;
}

interface AppStore {
  wsConnected: boolean;
  session: LiveSessionState;
  transcripts: TranscriptItem[];
  levels: Record<string, AudioLevelSample>;
  serviceStatus: Record<string, { status: string; message: string }>;
  usageLive: { input_tokens: number; output_tokens: number };
  theme: "light" | "dark";
  language: UiLanguage;
  compactMode: boolean;
  showOnboarding: boolean;
  toasts: ToastNotice[];
  sendWsCommand: ((payload: Record<string, unknown>) => void) | null;
  interview: InterviewLiveState;
  interviewTurns: InterviewTurn[];

  setWsConnected: (connected: boolean) => void;
  setSession: (session: LiveSessionState) => void;
  setInterview: (interview: InterviewLiveState) => void;
  upsertInterviewTurn: (turn: InterviewTurn) => void;
  patchInterviewAnswerChunk: (turnId: string, fullText: string, latencyMs: number) => void;
  clearInterviewTurns: () => void;
  pushTranscript: (item: TranscriptItem) => void;
  clearTranscripts: () => void;
  updateLevel: (sample: AudioLevelSample) => void;
  updateServiceStatus: (component: string, status: string, message: string) => void;
  setUsageLive: (u: { input_tokens: number; output_tokens: number }) => void;
  setTheme: (theme: "light" | "dark") => void;
  setLanguage: (lang: UiLanguage) => void;
  setCompactMode: (enabled: boolean) => void;
  setShowOnboarding: (show: boolean) => void;
  setSendWsCommand: (fn: ((payload: Record<string, unknown>) => void) | null) => void;
  notify: (kind: ToastNotice["kind"], message: string) => void;
  dismissToast: (id: string) => void;
}

const DEFAULT_SESSION: LiveSessionState = {
  active: false,
  paused: false,
  meeting_id: null,
  title: null,
  platform: "zoom",
  mode: "bidirectional",
  tone: "professional",
  vad_mode: "auto",
  mute_outgoing_tts: false,
  mute_incoming_tts: false,
  push_to_talk_active: false,
  auto_delivery_enabled: true,
  duration_seconds: 0,
  latency_ms: 0,
  gemini_status: "idle",
  audio_status: "idle",
  pending_preview_text: null,
  isolation_stats: {},
};

const DEFAULT_INTERVIEW: InterviewLiveState = {
  active: false,
  detection_paused: false,
  generating: false,
  session_id: null,
  title: null,
  interview_type: "technical",
  target_role: "",
  display_mode: "learning",
  answer_length: "short",
  tone: "professional",
  context_window_size: 8,
  is_mock_interview: false,
  ai_answers_enabled: true,
  audio_status: "idle",
  transcription_status: "idle",
  duration_seconds: 0,
  latency_ms: 0,
  live_transcript: "",
  current_turn: null,
  turns_count: 0,
};

export const useAppStore = create<AppStore>((set) => ({
  wsConnected: false,
  session: DEFAULT_SESSION,
  transcripts: [],
  levels: {},
  serviceStatus: {},
  usageLive: { input_tokens: 0, output_tokens: 0 },
  theme: (localStorage.getItem("lb_theme") as "light" | "dark") || "dark",
  language: (localStorage.getItem("lb_lang") as UiLanguage) || "en",
  compactMode: false,
  showOnboarding: false,
  toasts: [],
  sendWsCommand: null,
  interview: DEFAULT_INTERVIEW,
  interviewTurns: [],

  setWsConnected: (wsConnected) => set({ wsConnected }),
  setSession: (session) => set({ session }),
  setInterview: (interview) => set({ interview }),
  upsertInterviewTurn: (turn) =>
    set((s) => {
      const idx = s.interviewTurns.findIndex((t) => t.id === turn.id);
      const next = [...s.interviewTurns];
      if (idx >= 0) next[idx] = { ...next[idx], ...turn };
      else next.push(turn);
      return {
        interviewTurns: next.slice(-50),
        interview: { ...s.interview, current_turn: idx >= 0 ? next[idx] : turn },
      };
    }),
  patchInterviewAnswerChunk: (turnId, fullText, latencyMs) =>
    set((s) => {
      const next = s.interviewTurns.map((t) =>
        t.id === turnId ? { ...t, answer_english: fullText, latency_ms: latencyMs } : t,
      );
      const updatedCurrent =
        s.interview.current_turn?.id === turnId
          ? { ...s.interview.current_turn, answer_english: fullText, latency_ms: latencyMs }
          : s.interview.current_turn;
      return {
        interviewTurns: next,
        interview: { ...s.interview, current_turn: updatedCurrent, latency_ms: latencyMs },
      };
    }),
  clearInterviewTurns: () => set({ interviewTurns: [] }),
  pushTranscript: (item) =>
    set((s) => {
      const idx = s.transcripts.findIndex((t) => t.id === item.id);
      if (idx >= 0) {
        const next = [...s.transcripts];
        next[idx] = item;
        return { transcripts: next };
      }
      return { transcripts: [...s.transcripts.slice(-199), item] };
    }),
  clearTranscripts: () => set({ transcripts: [] }),
  updateLevel: (sample) =>
    set((s) => ({ levels: { ...s.levels, [sample.channel]: sample } })),
  updateServiceStatus: (component, status, message) =>
    set((s) => ({
      serviceStatus: { ...s.serviceStatus, [component]: { status, message } },
    })),
  setUsageLive: (usageLive) => set({ usageLive }),
  setTheme: (theme) => {
    localStorage.setItem("lb_theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
    set({ theme });
  },
  setLanguage: (language) => {
    localStorage.setItem("lb_lang", language);
    set({ language });
  },
  setCompactMode: (compactMode) => set({ compactMode }),
  setShowOnboarding: (showOnboarding) => set({ showOnboarding }),
  setSendWsCommand: (sendWsCommand) => set({ sendWsCommand }),
  notify: (kind, message) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    set((s) => ({ toasts: [...s.toasts.slice(-4), { id, kind, message }] }));
    window.setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
    }, 4500);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));
