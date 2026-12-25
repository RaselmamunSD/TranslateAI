export interface AudioDevice {
  id: string;
  index: number;
  name: string;
  host_api: string;
  max_input_channels: number;
  max_output_channels: number;
  default_sample_rate: number;
  is_default_input: boolean;
  is_default_output: boolean;
  is_loopback: boolean;
  is_virtual_cable: boolean;
  is_bluetooth: boolean;
  role_hints: string[];
  health: string;
  backend: string;
  is_input: boolean;
  is_output: boolean;
}

export interface RoutingRecommendation {
  physical_mic_id: string | null;
  virtual_mic_output_id: string | null;
  headphones_output_id: string | null;
  loopback_input_id: string | null;
  vb_cable_detected: boolean;
  wasapi_available: boolean;
  meeting_app_mic_instruction: string;
  meeting_app_speaker_instruction: string;
  warnings: string[];
  isolation_safe: boolean;
}

export interface AudioDevicesResponse {
  devices: AudioDevice[];
  recommendation: RoutingRecommendation;
  backend_name: string;
}

export interface AudioLevelSample {
  channel: "mic" | "loopback" | "outgoing_tts" | "incoming_tts";
  rms: number;
  peak: number;
  dbfs: number;
  is_speech: boolean;
  clipped: boolean;
}

export interface LiveSessionState {
  active: boolean;
  paused: boolean;
  meeting_id: string | null;
  title: string | null;
  platform: string;
  mode: string;
  tone: string;
  vad_mode: string;
  mute_outgoing_tts: boolean;
  mute_incoming_tts: boolean;
  push_to_talk_active: boolean;
  auto_delivery_enabled: boolean;
  duration_seconds: number;
  latency_ms: number;
  gemini_status: string;
  audio_status: string;
  pending_preview_text: string | null;
  isolation_stats: Record<string, number>;
}

export interface TranscriptItem {
  id: string;
  meeting_id: string | null;
  direction: string;
  speaker: string;
  source_language: string;
  target_language: string;
  source_text: string;
  translated_text: string;
  corrected_text?: string | null;
  latency_ms: number;
  warning_flags: string[];
  requires_preview?: boolean;
  has_commitment_risk?: boolean;
  is_final: boolean;
  created_at: string;
}

export interface MeetingSession {
  id: string;
  title: string;
  platform: string;
  mode: string;
  tone: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number;
  avg_latency_ms: number;
  total_input_tokens: number;
  total_output_tokens: number;
  user_consent_granted: boolean;
  client_consent_confirmed: boolean;
  transcript_storage_enabled: boolean;
  summary_text: string | null;
  action_items: string[];
  extracted_terms: string[];
  transcripts?: TranscriptItem[];
}

export interface GlossaryTerm {
  id: string;
  term: string;
  preferred_translation: string;
  category: string;
  pronunciation_hint: string;
  notes: string;
  preserve_exact: boolean;
  created_at: string;
}

export interface VoiceOption {
  name: string;
  style: string;
  description: string;
  recommended_for: string;
}

export interface AppSettings {
  gemini_key_configured: boolean;
  gemini_key_hint: string;
  gemini_key_source: string;
  live_model: string;
  text_model: string;
  outgoing_voice: string;
  incoming_voice: string;
  speech_speed: number;
  voice_cloning_enabled: boolean;
  default_mode: string;
  communication_style: string;
  auto_delivery_enabled: boolean;
  preview_sensitive_info: boolean;
  warn_uncertain_numbers: boolean;
  improve_grammar: boolean;
  mix_language_support: boolean;
  physical_mic_id: string | null;
  virtual_mic_output_id: string | null;
  headphones_output_id: string | null;
  loopback_input_id: string | null;
  input_gain: number;
  outgoing_gain: number;
  incoming_gain: number;
  noise_suppression_enabled: boolean;
  noise_suppression_strength: number;
  agc_enabled: boolean;
  echo_guard_enabled: boolean;
  auto_reconnect_devices: boolean;
  vad_mode: "auto" | "push_to_talk";
  push_to_talk_key: string;
  store_transcripts_by_default: boolean;
  record_audio_by_default: boolean;
  require_client_consent_reminder: boolean;
  retention_days: number;
  ui_language: "en" | "bn";
  theme: "light" | "dark" | "system";
  onboarding_completed: boolean;
  updated_at: string;
}

export interface UsageSummary {
  total_input_tokens: number;
  total_output_tokens: number;
  total_audio_seconds: number;
  total_estimated_cost_usd: number;
  session_count: number;
  by_model: Record<string, { input_tokens: number; output_tokens: number; estimated_cost_usd: number; calls: number }>;
  recent_records: Array<{
    id: string;
    model: string;
    operation: string;
    input_tokens: number;
    output_tokens: number;
    estimated_cost_usd: number;
    created_at: string;
  }>;
}

export interface EmploymentItem {
  company: string;
  role: string;
  duration: string;
  highlights: string;
}

export interface ProjectItem {
  name: string;
  stack: string;
  description: string;
  role: string;
}

export interface CandidateProfile {
  full_name: string;
  professional_title: string;
  years_experience: number;
  technical_skills: string[];
  employment_history: EmploymentItem[];
  previous_projects: ProjectItem[];
  certifications: string[];
  github_url: string;
  portfolio_url: string;
  linkedin_info: string;
  career_objectives: string;
  strengths: string;
  weaknesses: string;
  preferred_language: "en" | "bn";
  preferred_answer_length: "short" | "medium" | "detailed";
  custom_instructions: string;
  resume_filename: string;
  raw_resume_text: string;
  updated_at?: string;
}

export interface ResumeParseDraft {
  filename: string;
  extracted_text: string;
  suggested_profile: CandidateProfile;
  parser_method: "gemini" | "heuristic";
  warnings: string[];
}

export interface InterviewTurn {
  id: string;
  turn_index: number;
  question_text: string;
  question_bengali: string;
  answer_english: string;
  answer_bengali: string;
  technical_explanation: string;
  keywords: string[];
  follow_ups: string[];
  star_breakdown: Record<string, string>;
  consistency_warnings: string[];
  is_follow_up: boolean;
  latency_ms: number;
  created_at: string;
}

export interface InterviewLiveState {
  active: boolean;
  detection_paused: boolean;
  generating: boolean;
  session_id: string | null;
  title: string | null;
  interview_type: string;
  target_role: string;
  display_mode: "quick" | "learning" | "technical" | "star";
  answer_length: "short" | "medium" | "detailed";
  tone: "professional" | "friendly" | "formal" | "casual";
  context_window_size: number;
  is_mock_interview: boolean;
  ai_answers_enabled: boolean;
  audio_status: string;
  transcription_status: string;
  duration_seconds: number;
  latency_ms: number;
  live_transcript: string;
  current_turn: InterviewTurn | null;
  turns_count: number;
}

export interface InterviewSessionSummary {
  id: string;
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
  store_transcripts: boolean;
  status: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number;
  turns?: InterviewTurn[];
}
