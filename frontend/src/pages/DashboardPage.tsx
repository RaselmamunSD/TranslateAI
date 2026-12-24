import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  Clock,
  Headphones,
  Mic,
  Pause,
  Play,
  ShieldAlert,
  Sparkles,
  Square,
  Zap,
} from "lucide-react";
import { LevelMeter } from "@/components/audio/AudioWidgets";
import { Badge, Button, Card, Input, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { translations } from "@/i18n";
import { api } from "@/lib/api";
import { formatDuration, formatRelativeTime, MODE_LABELS, PLATFORM_LABELS, TONE_LABELS } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function DashboardPage() {
  const { session, setSession, transcripts, levels, usageLive, language, notify } = useAppStore();
  const t = translations[language];

  const [title, setTitle] = useState("Client Discovery Call");
  const [platform, setPlatform] = useState("zoom");
  const [mode, setMode] = useState("bidirectional");
  const [tone, setTone] = useState("professional");
  const [userConsent, setUserConsent] = useState(true);
  const [clientConsent, setClientConsent] = useState(false);
  const [storeTranscripts, setStoreTranscripts] = useState(false);
  const [tickDuration, setTickDuration] = useState(session.duration_seconds);

  const { data: meetings = [] } = useQuery({
    queryKey: ["meetings-recent"],
    queryFn: () => api.listMeetings(),
    refetchInterval: 15000,
  });

  const { data: devicesData } = useQuery({
    queryKey: ["audio-devices"],
    queryFn: api.getAudioDevices,
    staleTime: 20000,
  });

  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
  });

  useEffect(() => {
    setTickDuration(session.duration_seconds);
    if (!session.active || session.paused) return;
    const id = window.setInterval(() => setTickDuration((d) => d + 1), 1000);
    return () => window.clearInterval(id);
  }, [session.active, session.paused, session.duration_seconds]);

  const handleStart = async () => {
    if (!userConsent) {
      notify("warning", "Please confirm microphone & AI audio processing consent first.");
      return;
    }
    try {
      const next = await api.startMeeting({
        title: title.trim() || "Client Meeting",
        platform,
        mode,
        tone,
        user_consent_granted: userConsent,
        client_consent_confirmed: clientConsent,
        store_transcripts: storeTranscripts,
      });
      setSession(next);
      notify("success", "Meeting translation started.");
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    }
  };

  const handleStop = async () => {
    try {
      const next = await api.stopMeeting();
      setSession(next);
      notify("info", "Meeting stopped cleanly.");
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    }
  };

  const handlePauseResume = async () => {
    try {
      const next = session.paused ? await api.resumeMeeting() : await api.pauseMeeting();
      setSession(next);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    }
  };

  const statusTone = (s: string): "emerald" | "amber" | "rose" | "neutral" => {
    if (s === "healthy" || s === "active") return "emerald";
    if (s === "degraded") return "amber";
    if (s === "error") return "rose";
    return "neutral";
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title={t.dashboard.title}
        description={t.dashboard.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!session.active ? (
              <Button onClick={handleStart}>
                <Play className="h-4 w-4" />
                {t.actions.startMeeting}
              </Button>
            ) : (
              <>
                <Button variant="secondary" onClick={handlePauseResume}>
                  {session.paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                  {session.paused ? t.actions.resume : t.actions.pause}
                </Button>
                <Button variant="danger" onClick={handleStop}>
                  <Square className="h-4 w-4" />
                  {t.actions.stopMeeting}
                </Button>
              </>
            )}
          </div>
        }
      />

      {/* API Key Notice */}
      {settings && !settings.gemini_key_configured && (
        <Card className="flex flex-col gap-3 border-amber-500/35 bg-amber-500/5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <ShieldAlert className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
            <div>
              <div className="text-sm font-semibold text-fg">Gemini API Key Not Configured</div>
              <div className="text-xs text-muted">
                Audio routing diagnostics work immediately. Add your server-side Gemini API key to activate real-time speech translation.
              </div>
            </div>
          </div>
          <Link to="/api-usage">
            <Button variant="outline" size="sm">Configure API Key</Button>
          </Link>
        </Card>
      )}

      {/* KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>{t.dashboard.activeDuration}</span>
            <Clock className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="font-mono text-2xl font-bold text-fg">{formatDuration(tickDuration)}</div>
          <div className="text-xs text-muted">{MODE_LABELS[session.mode] || session.mode}</div>
        </Card>

        <Card className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>{t.dashboard.latency}</span>
            <Zap className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="font-mono text-2xl font-bold text-fg">
            {session.latency_ms > 0 ? `${session.latency_ms.toFixed(0)} ms` : "—"}
          </div>
          <div className="text-xs text-muted">Target: 2–5s under good network</div>
        </Card>

        <Card className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>{t.dashboard.aiStatus}</span>
            <Sparkles className="h-4 w-4 text-emerald-500" />
          </div>
          <div>
            <Badge tone={statusTone(session.gemini_status)} className="capitalize">
              {session.gemini_status}
            </Badge>
          </div>
          <div className="text-xs text-muted truncate">
            {settings?.live_model || "gemini-4-live"}
          </div>
        </Card>

        <Card className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Tokens (Session)</span>
            <Activity className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="font-mono text-2xl font-bold text-fg">
            {(usageLive.input_tokens + usageLive.output_tokens).toLocaleString()}
          </div>
          <div className="text-xs text-muted">
            In: {usageLive.input_tokens} • Out: {usageLive.output_tokens}
          </div>
        </Card>
      </div>

      {/* Session Launch Panel + Meters */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="space-y-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-fg">Meeting Configuration & Consent</h2>
            <Badge tone={devicesData?.recommendation.vb_cable_detected ? "emerald" : "amber"}>
              {devicesData?.recommendation.vb_cable_detected ? "VB-CABLE Ready" : "VB-CABLE Missing"}
            </Badge>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Meeting Title</label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Upwork Technical Call" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Platform</label>
              <Select value={platform} onChange={(e) => setPlatform(e.target.value)}>
                {Object.entries(PLATFORM_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>{label}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Translation Mode</label>
              <Select value={mode} onChange={(e) => setMode(e.target.value)}>
                {Object.entries(MODE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>{label}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Speaking Tone</label>
              <Select value={tone} onChange={(e) => setTone(e.target.value)}>
                {Object.entries(TONE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>{label}</option>
                ))}
              </Select>
            </div>
          </div>

          <div className="space-y-2.5 border-t border-border pt-3">
            <Switch
              checked={userConsent}
              onCheckedChange={setUserConsent}
              label="I consent to real-time AI audio translation"
              description="Audio is streamed to Google Gemini API only while a meeting is active."
            />
            <Switch
              checked={clientConsent}
              onCheckedChange={setClientConsent}
              label="Client informed / consent confirmed (recommended)"
              description="Keep AI translation transparent during client calls."
            />
            <Switch
              checked={storeTranscripts}
              onCheckedChange={setStoreTranscripts}
              label="Save transcript to Meeting History (off by default)"
              description="When disabled, transcripts exist only in memory during the call."
            />
          </div>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-fg">Audio Levels</h2>
            <Link to="/audio" className="text-xs font-medium text-emerald-500 hover:underline">
              Configure
            </Link>
          </div>
          <LevelMeter label="Outgoing Mic (Bangla)" sample={levels.mic} accent="emerald" />
          <LevelMeter label="Virtual Mic Out (English)" sample={levels.outgoing_tts} accent="emerald" />
          <LevelMeter label="Incoming Loopback (Client)" sample={levels.loopback} accent="sky" />
          <LevelMeter label="Private Headphones (Bangla)" sample={levels.incoming_tts} accent="sky" />
          <div className="rounded-xl bg-surface-elevated p-3 text-xs text-muted space-y-1">
            <div className="flex items-center gap-1.5 font-medium text-fg">
              <Mic className="h-3.5 w-3.5 text-emerald-500" />
              Backend: {devicesData?.backend_name || "detecting..."}
            </div>
            <div className="flex items-center gap-1.5">
              <Headphones className="h-3.5 w-3.5 text-sky-500" />
              {devicesData?.devices.length ?? 0} audio endpoints detected
            </div>
          </div>
        </Card>
      </div>

      {/* Live Transcript Preview & Recent Meetings */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-fg">{t.dashboard.liveTranscript}</h2>
            <Link to="/live" className="text-xs font-medium text-emerald-500 hover:underline">
              Open Full View
            </Link>
          </div>
          {transcripts.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border py-10 text-center text-xs text-muted">
              {t.dashboard.noTranscript}
            </div>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {transcripts.slice(-6).map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-border bg-surface-elevated/60 p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between text-muted">
                    <span className="font-semibold text-fg">
                      {item.speaker === "user" ? "You (BN → EN)" : "Client (EN → BN)"}
                    </span>
                    <span>{item.latency_ms > 0 ? `${item.latency_ms.toFixed(0)} ms` : ""}</span>
                  </div>
                  <div className="text-muted">{item.source_text}</div>
                  <div className="font-medium text-fg">{item.translated_text}</div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-fg">{t.dashboard.recentMeetings}</h2>
            <Link to="/history" className="text-xs font-medium text-emerald-500 hover:underline">
              View All
            </Link>
          </div>
          {meetings.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border py-10 text-center text-xs text-muted">
              {t.dashboard.noMeetings}
            </div>
          ) : (
            <div className="space-y-2">
              {meetings.slice(0, 5).map((m) => (
                <Link
                  key={m.id}
                  to="/history"
                  className="flex items-center justify-between rounded-xl border border-border bg-surface-elevated/50 px-3.5 py-2.5 hover:border-emerald-500/40 transition"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium text-fg">{m.title}</div>
                    <div className="text-[11px] text-muted">
                      {PLATFORM_LABELS[m.platform] || m.platform} • {formatRelativeTime(m.started_at)}
                    </div>
                  </div>
                  <Badge tone="neutral">{formatDuration(m.duration_seconds)}</Badge>
                </Link>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
