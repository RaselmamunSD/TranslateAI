import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDuration(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  const pad = (n: number) => n.toString().padStart(2, "0");
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

export function formatRelativeTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const MODE_LABELS: Record<string, string> = {
  bidirectional: "Bidirectional (BN ↔ EN)",
  bn_to_en: "Bangla → English Only",
  en_to_bn: "English → Bangla Only",
  transcript_only: "Transcript Only",
  tts_only: "Text-to-Speech Mode",
};

export const TONE_LABELS: Record<string, string> = {
  professional: "Professional",
  friendly: "Friendly",
  formal: "Formal",
  casual: "Casual",
};

export const PLATFORM_LABELS: Record<string, string> = {
  upwork_builtin: "Upwork Built-in Call",
  upwork_zoom: "Upwork Zoom",
  fiverr_zoom: "Fiverr Zoom",
  google_meet: "Google Meet",
  microsoft_teams: "Microsoft Teams",
  zoom: "Zoom",
  discord: "Discord",
  other: "Other App",
};
