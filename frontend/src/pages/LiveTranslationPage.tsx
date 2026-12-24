import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Mic,
  MicOff,
  Pause,
  Play,
  Send,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { LevelMeter } from "@/components/audio/AudioWidgets";
import { Badge, Button, Card, Input, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { MODE_LABELS, TONE_LABELS } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function LiveTranslationPage() {
  const {
    session,
    setSession,
    transcripts,
    clearTranscripts,
    levels,
    sendWsCommand,
    notify,
  } = useAppStore();

  const [fallbackInput, setFallbackInput] = useState("");
  const [fallbackDir, setFallbackDir] = useState<"bn-en" | "en-bn">("bn-en");
  const [fallbackResult, setFallbackResult] = useState<string>("");
  const [fallbackWarnings, setFallbackWarnings] = useState<string[]>([]);
  const [translating, setTranslating] = useState(false);
  const [previewDraft, setPreviewDraft] = useState("");

  useEffect(() => {
    if (session.pending_preview_text) setPreviewDraft(session.pending_preview_text);
  }, [session.pending_preview_text]);

  // Keyboard shortcuts: Ctrl+Shift+M mute outgoing, Ctrl+Shift+P pause/resume, Hold Space for PTT
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "m") {
        e.preventDefault();
        void api.updateControls({ mute_outgoing_tts: !session.mute_outgoing_tts }).then(setSession);
      } else if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "p" && session.active) {
        e.preventDefault();
        void (session.paused ? api.resumeMeeting() : api.pauseMeeting()).then(setSession);
      } else if (e.code === "Space" && session.active && session.vad_mode === "push_to_talk" && !e.repeat) {
        e.preventDefault();
        sendWsCommand?.({ action: "ptt", active: true });
      }
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === "Space" && session.active && session.vad_mode === "push_to_talk") {
        sendWsCommand?.({ action: "ptt", active: false });
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
    };
  }, [session, sendWsCommand, setSession]);

  const handleFallbackTranslate = async () => {
    if (!fallbackInput.trim()) return;
    setTranslating(true);
    setFallbackWarnings([]);
    try {
      const res = await api.translateText({
        text: fallbackInput.trim(),
        source_language: fallbackDir === "bn-en" ? "bn-BD" : "en-US",
        target_language: fallbackDir === "bn-en" ? "en-US" : "bn-BD",
        tone: session.tone || "professional",
        improve_grammar: true,
        deliver_tts: false,
      });
      setFallbackResult(res.translated_text);
      setFallbackWarnings(res.warnings);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setTranslating(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Live Translation Studio"
        description="Control real-time direction, mute channels independently, review sensitive messages, or use text fallback."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={clearTranscripts}>
              <Trash2 className="h-3.5 w-3.5" />
              Clear View
            </Button>
            {session.active && (
              <>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => (session.paused ? api.resumeMeeting() : api.pauseMeeting()).then(setSession)}
                >
                  {session.paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                  {session.paused ? "Resume" : "Pause"}
                </Button>
                <Button variant="danger" size="sm" onClick={() => api.stopMeeting().then(setSession)}>
                  <Square className="h-3.5 w-3.5" />
                  Stop
                </Button>
              </>
            )}
          </div>
        }
      />

      {/* Sensitive Info / Commitment Preview Gate */}
      {session.pending_preview_text && (
        <Card className="border-amber-500/45 bg-amber-500/5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-500">
            <AlertTriangle className="h-4 w-4" />
            Manual Confirmation Required Before Sending to Client
          </div>
          <p className="text-xs text-muted">
            Sensitive details or commitment wording (price, deadline, agreement) detected. Edit if needed before delivering:
          </p>
          <Input value={previewDraft} onChange={(e) => setPreviewDraft(e.target.value)} />
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={() => {
                sendWsCommand?.({ action: "approve_preview", text: previewDraft });
                notify("success", "Approved message queued for speech output.");
              }}
            >
              <Check className="h-3.5 w-3.5" />
              Approve & Speak
            </Button>
            <Button
              size="sm"
              variant="danger"
              onClick={() => sendWsCommand?.({ action: "reject_preview" })}
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </Button>
          </div>
        </Card>
      )}

      {/* Control Bar */}
      <Card className="grid gap-4 md:grid-cols-2 xl:grid-cols-4 items-end">
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Translation Mode</label>
          <Select
            value={session.mode}
            onChange={(e) => api.updateControls({ mode: e.target.value }).then(setSession)}
          >
            {Object.entries(MODE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>{label}</option>
            ))}
          </Select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Communication Style</label>
          <Select
            value={session.tone}
            onChange={(e) => api.updateControls({ tone: e.target.value }).then(setSession)}
          >
            {Object.entries(TONE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>{label}</option>
            ))}
          </Select>
        </div>
        <div className="flex gap-2">
          <Button
            className="flex-1"
            variant={session.mute_outgoing_tts ? "danger" : "secondary"}
            onClick={() => api.updateControls({ mute_outgoing_tts: !session.mute_outgoing_tts }).then(setSession)}
          >
            {session.mute_outgoing_tts ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4 text-emerald-500" />}
            {session.mute_outgoing_tts ? "Out Muted" : "Out Voice"}
          </Button>
          <Button
            className="flex-1"
            variant={session.mute_incoming_tts ? "danger" : "secondary"}
            onClick={() => api.updateControls({ mute_incoming_tts: !session.mute_incoming_tts }).then(setSession)}
          >
            {session.mute_incoming_tts ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4 text-sky-500" />}
            {session.mute_incoming_tts ? "In Muted" : "In Voice"}
          </Button>
        </div>
        <Switch
          checked={session.auto_delivery_enabled}
          onCheckedChange={(v) => api.updateControls({ auto_delivery_enabled: v }).then(setSession)}
          label="Auto-deliver English voice"
          description="Disable to inspect transcripts before speaking"
        />
      </Card>

      {/* Meters */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <LevelMeter label="Outgoing Mic (Bangla Input)" sample={levels.mic} accent="emerald" />
          <LevelMeter label="Virtual Mic Output (English)" sample={levels.outgoing_tts} accent="emerald" />
        </Card>
        <Card className="space-y-3">
          <LevelMeter label="Incoming Loopback (Client English)" sample={levels.loopback} accent="sky" />
          <LevelMeter label="Private Headphones (Bangla)" sample={levels.incoming_tts} accent="sky" />
        </Card>
      </div>

      {/* Live Transcript Stream */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-fg">Real-Time Bilingual Transcript</h2>
          <span className="text-xs text-muted">Shortcuts: Ctrl+Shift+M mute • Ctrl+Shift+P pause • Space (PTT)</span>
        </div>
        <div className="max-h-[420px] min-h-[220px] space-y-3 overflow-y-auto pr-1">
          {transcripts.length === 0 ? (
            <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-border text-sm text-muted">
              No live utterances yet. Start a meeting on the Dashboard or test the Text Fallback translator below.
            </div>
          ) : (
            transcripts.map((item) => (
              <div
                key={item.id}
                className={`rounded-xl border p-3.5 space-y-1.5 ${
                  item.speaker === "user"
                    ? "border-emerald-500/25 bg-emerald-500/5"
                    : "border-sky-500/25 bg-sky-500/5"
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-xs">
                  <Badge tone={item.speaker === "user" ? "emerald" : "blue"}>
                    {item.speaker === "user" ? "You • BN → EN" : "Client • EN → BN"}
                  </Badge>
                  <span className="font-mono text-muted">
                    {item.latency_ms > 0 ? `${item.latency_ms.toFixed(0)} ms` : ""}
                  </span>
                </div>
                {item.source_text && (
                  <p className="text-xs text-muted">{item.source_text}</p>
                )}
                <p className="text-sm font-medium text-fg leading-relaxed">
                  {item.corrected_text || item.translated_text}
                </p>
                {item.warning_flags?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {item.warning_flags.map((w, i) => (
                      <Badge key={i} tone="amber">
                        <AlertTriangle className="h-3 w-3" />
                        {w}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </Card>

      {/* Text Fallback Translation */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-fg">Text Translation Fallback & Grammar Assistant</h2>
            <p className="text-xs text-muted">
              Useful during unstable networks, written chat follow-ups, or when testing mixed Bangla-English phrasing.
            </p>
          </div>
          <Select
            className="w-44"
            value={fallbackDir}
            onChange={(e) => setFallbackDir(e.target.value as "bn-en" | "en-bn")}
          >
            <option value="bn-en">Bangla → English</option>
            <option value="en-bn">English → Bangla</option>
          </Select>
        </div>
        <div className="flex gap-2">
          <Input
            value={fallbackInput}
            onChange={(e) => setFallbackInput(e.target.value)}
            placeholder={
              fallbackDir === "bn-en"
                ? "লিখুন... যেমন: আমরা FastAPI এবং PostgreSQL দিয়ে প্রজেক্টটা ৫ দিনে ডেলিভারি দেব।"
                : "Type English text to translate into natural Bengali..."
            }
            onKeyDown={(e) => e.key === "Enter" && handleFallbackTranslate()}
          />
          <Button onClick={handleFallbackTranslate} disabled={translating}>
            <Send className="h-4 w-4" />
            {translating ? "Translating..." : "Translate"}
          </Button>
        </div>
        {fallbackResult && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3.5 space-y-2">
            <p className="text-sm font-medium text-fg">{fallbackResult}</p>
            {fallbackWarnings.map((w, i) => (
              <div key={i} className="flex items-center gap-1.5 text-xs text-amber-500">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                {w}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
