import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Copy,
  Edit3,
  History,
  Minimize2,
  Pause,
  Play,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  UserCheck,
  X,
} from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { formatRelativeTime, TONE_LABELS } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

const INTERVIEW_TYPES = [
  { value: "hr", label: "HR Interview" },
  { value: "behavioral", label: "Behavioral Interview" },
  { value: "technical", label: "Technical Interview" },
  { value: "devops", label: "DevOps Interview" },
  { value: "backend", label: "Backend Developer Interview" },
  { value: "python", label: "Python Interview" },
  { value: "django", label: "Django Interview" },
  { value: "fastapi", label: "FastAPI Interview" },
  { value: "aws", label: "AWS Interview" },
  { value: "system_design", label: "System Design Interview" },
  { value: "freelance_discovery", label: "Freelance Client Discovery Call" },
  { value: "project_discussion", label: "Project Discussion" },
  { value: "salary_negotiation", label: "Salary Negotiation" },
  { value: "custom", label: "Custom Interview" },
];

export function InterviewAssistantPage() {
  const qc = useQueryClient();
  const { interview, setInterview, interviewTurns, clearInterviewTurns, notify } = useAppStore();

  const [title, setTitle] = useState("Backend Engineering Interview");
  const [interviewType, setInterviewType] = useState("technical");
  const [targetRole, setTargetRole] = useState("Python / FastAPI Backend Developer");
  const [jobDescription, setJobDescription] = useState("");
  const [displayMode, setDisplayMode] = useState<"quick" | "learning" | "technical" | "star">("learning");
  const [answerLength, setAnswerLength] = useState<"short" | "medium" | "detailed">("short");
  const [tone, setTone] = useState<"professional" | "friendly" | "formal" | "casual">("professional");
  const [contextWindow, setContextWindow] = useState(8);
  const [aiAnswersEnabled, setAiAnswersEnabled] = useState(true);
  const [consent, setConsent] = useState(true);
  const [storeTranscripts, setStoreTranscripts] = useState(false);

  const [manualQ, setManualQ] = useState("");
  const [editing, setEditing] = useState(false);
  const [editDraft, setEditDraft] = useState("");
  const [bnExplain, setBnExplain] = useState("");
  const [floatingOpen, setFloatingOpen] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [transforming, setTransforming] = useState(false);

  const activeTurn = interview.current_turn;

  const { data: history = [] } = useQuery({
    queryKey: ["interview-history"],
    queryFn: api.listInterviewSessions,
    enabled: showHistory,
  });

  useEffect(() => {
    if (activeTurn && !editing) setEditDraft(activeTurn.answer_english);
    setBnExplain("");
  }, [activeTurn?.id]);

  // Keyboard shortcuts for fast assisted practice/reading
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "c" && activeTurn?.answer_english) {
        e.preventDefault();
        void navigator.clipboard.writeText(editDraft || activeTurn.answer_english);
        notify("success", "Answer copied to clipboard.");
      } else if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "r" && activeTurn?.question_text) {
        e.preventDefault();
        void runTransform("regenerate");
      } else if (e.ctrlKey && e.shiftKey && e.code === "Space" && interview.active) {
        e.preventDefault();
        void (interview.detection_paused ? api.resumeInterview() : api.pauseInterview()).then(setInterview);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [activeTurn, editDraft, interview]);

  const handleStart = async () => {
    if (!consent) {
      notify("warning", "Please confirm consent before starting audio processing.");
      return;
    }
    try {
      clearInterviewTurns();
      const next = await api.startInterview({
        title: title.trim() || "Interview Session",
        interview_type: interviewType,
        target_role: targetRole.trim(),
        job_description: jobDescription.trim(),
        display_mode: displayMode,
        answer_length: answerLength,
        tone,
        context_window_size: contextWindow,
        is_mock_interview: false,
        ai_answers_enabled: aiAnswersEnabled,
        user_consent_granted: consent,
        store_transcripts: storeTranscripts,
      });
      setInterview(next);
      notify("success", "Interview Assistant active (receive-only — never speaks into meeting).");
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    }
  };

  const handleStop = async () => {
    try {
      const next = await api.stopInterview();
      setInterview(next);
      qc.invalidateQueries({ queryKey: ["interview-history"] });
      notify("info", "Interview Assistant stopped.");
    } catch (e) {
      notify("error", String(e));
    }
  };

  const handleManualSubmit = async () => {
    const q = manualQ.trim();
    if (!q) return;
    setManualQ("");
    try {
      await api.submitManualQuestion(q);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    }
  };

  const runTransform = async (
    action: "regenerate" | "shorten" | "expand" | "simplify" | "explain_bn",
  ) => {
    if (!activeTurn?.question_text) return;
    setTransforming(true);
    try {
      const res = await api.transformInterviewAnswer({
        action,
        question: activeTurn.question_text,
        current_answer: editDraft || activeTurn.answer_english,
        tone,
      });
      if (action === "explain_bn") {
        setBnExplain(res.result);
      } else {
        setEditDraft(res.result);
        useAppStore.setState((s) => ({
          interview: {
            ...s.interview,
            current_turn: s.interview.current_turn
              ? { ...s.interview.current_turn, answer_english: res.result }
              : null,
          },
        }));
      }
      notify("success", `Answer updated (${res.latency_ms.toFixed(0)} ms).`);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setTransforming(false);
    }
  };

  const deleteAllMut = useMutation({
    mutationFn: api.deleteAllInterviewSessions,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["interview-history"] });
      notify("success", "Interview history deleted.");
    },
  });

  const shownAnswer = editing ? editDraft : editDraft || activeTurn?.answer_english || "";

  return (
    <div className="space-y-6">
      <SectionHeader
        title="AI Interview Assistant"
        description="Distraction-free real-time question detection, Bengali meaning, and grounded English coaching. Never auto-speaks into your meeting."
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/interview-profile">
              <Button variant="secondary" size="sm">
                <UserCheck className="h-4 w-4" />
                Candidate Profile
              </Button>
            </Link>
            <Button variant="outline" size="sm" onClick={() => setFloatingOpen(!floatingOpen)}>
              <Minimize2 className="h-4 w-4" />
              Floating Card
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setShowHistory(!showHistory)}>
              <History className="h-4 w-4" />
              History
            </Button>
            {!interview.active ? (
              <Button onClick={handleStart}>
                <Play className="h-4 w-4" />
                Start Assistant
              </Button>
            ) : (
              <>
                <Button
                  variant="secondary"
                  onClick={() =>
                    (interview.detection_paused ? api.resumeInterview() : api.pauseInterview()).then(setInterview)
                  }
                >
                  {interview.detection_paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                  {interview.detection_paused ? "Resume Detection" : "Pause Detection"}
                </Button>
                <Button variant="danger" onClick={handleStop}>
                  <Square className="h-4 w-4" />
                  Stop
                </Button>
              </>
            )}
          </div>
        }
      />

      {/* Active Transparency Banner */}
      <Card className="flex flex-wrap items-center justify-between gap-3 border-emerald-500/30 bg-emerald-500/5 py-3">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Badge tone={interview.active ? "emerald" : "neutral"}>
            <ShieldCheck className="h-3.5 w-3.5" />
            {interview.active ? "AI Interview Assistant Active" : "Standby"}
          </Badge>
          <Badge tone="blue">Receive-Only • Never Speaks Into Meeting</Badge>
          <Badge tone={interview.audio_status === "active" ? "emerald" : "neutral"}>
            Audio: {interview.audio_status}
          </Badge>
          <Badge tone={interview.transcription_status === "healthy" ? "emerald" : "amber"}>
            STT: {interview.transcription_status}
          </Badge>
          {interview.latency_ms > 0 && (
            <span className="font-mono text-muted">{interview.latency_ms.toFixed(0)} ms</span>
          )}
        </div>
        <span className="text-[11px] text-muted">
          Use transparently where interview assistance is permitted.
        </span>
      </Card>

      {/* Setup Card (shown cleanly before starting) */}
      {!interview.active && (
        <Card className="space-y-4">
          <div className="grid gap-3 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Session Title</label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Interview Category</label>
              <Select value={interviewType} onChange={(e) => setInterviewType(e.target.value)}>
                {INTERVIEW_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>{t.label}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Target Job Role</label>
              <Input value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-muted">
              Job Description (optional — used for context-aware answers)
            </label>
            <textarea
              rows={3}
              value={jobDescription}
              onChange={(e) => setJobDescription(e.target.value)}
              placeholder="Paste the job description or Upwork/Fiverr project brief..."
              className="w-full rounded-xl border border-border bg-bg p-3 text-xs text-fg focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/25"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Display Mode</label>
              <Select
                value={displayMode}
                onChange={(e) => setDisplayMode(e.target.value as typeof displayMode)}
              >
                <option value="quick">Quick Answer Mode</option>
                <option value="learning">Learning Mode (BN + EN)</option>
                <option value="technical">Technical Mode</option>
                <option value="star">STAR Method Mode</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Answer Length</label>
              <Select
                value={answerLength}
                onChange={(e) => setAnswerLength(e.target.value as typeof answerLength)}
              >
                <option value="short">Short (1–2 sentences)</option>
                <option value="medium">Medium (3–5 sentences)</option>
                <option value="detailed">Detailed (6–10 sentences)</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Answer Tone</label>
              <Select value={tone} onChange={(e) => setTone(e.target.value as typeof tone)}>
                {Object.entries(TONE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Memory Window (turns)</label>
              <Input
                type="number"
                min={1}
                max={30}
                value={contextWindow}
                onChange={(e) => setContextWindow(Number(e.target.value))}
              />
            </div>
          </div>

          <div className="grid gap-3 border-t border-border pt-3 md:grid-cols-3">
            <Switch
              checked={consent}
              onCheckedChange={setConsent}
              label="Audio processing consent"
              description="Required before capturing loopback audio"
            />
            <Switch
              checked={aiAnswersEnabled}
              onCheckedChange={setAiAnswersEnabled}
              label="AI-generated answers"
              description="Disable for transcript-only practice"
            />
            <Switch
              checked={storeTranscripts}
              onCheckedChange={setStoreTranscripts}
              label="Save interview history"
              description="Disabled by default for privacy"
            />
          </div>
        </Card>
      )}

      {/* Mode Switcher & Manual Question Input */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2 space-y-2">
          <div className="flex items-center justify-between text-xs text-muted">
            <span>Manual Question Entry (if detection misses or for quick practice)</span>
            <span>Shortcuts: Ctrl+Shift+C copy • Ctrl+Shift+R regenerate</span>
          </div>
          <div className="flex gap-2">
            <Input
              value={manualQ}
              onChange={(e) => setManualQ(e.target.value)}
              placeholder="Type an interviewer question (e.g., How do you optimize PostgreSQL queries in FastAPI?)"
              onKeyDown={(e) => e.key === "Enter" && handleManualSubmit()}
            />
            <Button onClick={handleManualSubmit}>
              <Send className="h-4 w-4" />
              Ask AI
            </Button>
          </div>
        </Card>

        <Card className="flex items-center gap-2">
          <Select
            value={interview.active ? interview.display_mode : displayMode}
            onChange={(e) => {
              const mode = e.target.value as typeof displayMode;
              setDisplayMode(mode);
              if (interview.active) {
                void api.updateInterviewControls({ display_mode: mode }).then(setInterview);
              }
            }}
          >
            <option value="quick">Quick Answer</option>
            <option value="learning">Learning (BN+EN)</option>
            <option value="technical">Technical</option>
            <option value="star">STAR Method</option>
          </Select>
          <Select
            value={interview.active ? interview.tone : tone}
            onChange={(e) => {
              const nextTone = e.target.value as typeof tone;
              setTone(nextTone);
              if (interview.active) {
                void api.updateInterviewControls({ tone: nextTone }).then(setInterview);
              }
            }}
          >
            {Object.entries(TONE_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </Select>
        </Card>
      </div>

      {/* Main Distraction-Free Answer Canvas */}
      <Card className="space-y-5 border-emerald-500/25">
        {!activeTurn ? (
          <div className="py-14 text-center space-y-2">
            <Sparkles className="mx-auto h-7 w-7 text-emerald-500/70" />
            <div className="text-base font-medium text-fg">Waiting for an interviewer question...</div>
            <p className="text-xs text-muted">
              Start the assistant to listen via WASAPI loopback, or type a question above to see a streamed answer.
            </p>
          </div>
        ) : (
          <>
            {/* Question Header (hidden in Quick Answer mode) */}
            {(interview.active ? interview.display_mode : displayMode) !== "quick" && (
              <div className="space-y-2 border-b border-border pb-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge tone="blue">Question #{activeTurn.turn_index}</Badge>
                    {activeTurn.is_follow_up && <Badge tone="amber">Follow-up</Badge>}
                    {interview.generating && <Badge tone="emerald">Streaming Answer...</Badge>}
                  </div>
                  <span className="font-mono text-xs text-muted">
                    {activeTurn.latency_ms > 0 ? `First token: ${activeTurn.latency_ms.toFixed(0)} ms` : ""}
                  </span>
                </div>
                <p className="text-lg font-medium text-fg leading-snug">{activeTurn.question_text}</p>
                {activeTurn.question_bengali && (
                  <p className="text-sm text-sky-400">{activeTurn.question_bengali}</p>
                )}
              </div>
            )}

            {/* Consistency Warnings */}
            {activeTurn.consistency_warnings?.length > 0 && (
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-3 space-y-1">
                {activeTurn.consistency_warnings.map((w, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs text-amber-500">
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                    {w}
                  </div>
                ))}
              </div>
            )}

            {/* Large Readable Spoken English Answer */}
            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-500">
                Suggested English Answer (Read & Speak in Your Own Words)
              </div>
              {editing ? (
                <textarea
                  rows={5}
                  value={editDraft}
                  onChange={(e) => setEditDraft(e.target.value)}
                  className="w-full rounded-xl border border-emerald-500/50 bg-bg p-4 text-lg leading-relaxed text-fg focus:outline-none"
                />
              ) : (
                <div className="rounded-xl bg-surface-elevated/60 p-5 text-xl font-medium leading-relaxed text-fg whitespace-pre-wrap">
                  {shownAnswer || (interview.generating ? "Thinking..." : "No answer generated yet.")}
                </div>
              )}
            </div>

            {/* Action Toolbar */}
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  void navigator.clipboard.writeText(shownAnswer);
                  notify("success", "Answer copied.");
                }}
              >
                <Copy className="h-3.5 w-3.5" />
                Copy
              </Button>
              <Button variant="secondary" size="sm" onClick={() => setEditing(!editing)}>
                <Edit3 className="h-3.5 w-3.5" />
                {editing ? "Done Editing" : "Edit Answer"}
              </Button>
              <Button variant="outline" size="sm" disabled={transforming} onClick={() => runTransform("regenerate")}>
                <RefreshCw className={`h-3.5 w-3.5 ${transforming ? "animate-spin" : ""}`} />
                Regenerate
              </Button>
              <Button variant="outline" size="sm" disabled={transforming} onClick={() => runTransform("shorten")}>
                Shorten
              </Button>
              <Button variant="outline" size="sm" disabled={transforming} onClick={() => runTransform("expand")}>
                Expand
              </Button>
              <Button variant="outline" size="sm" disabled={transforming} onClick={() => runTransform("simplify")}>
                Simplify English
              </Button>
              <Button variant="outline" size="sm" disabled={transforming} onClick={() => runTransform("explain_bn")}>
                Explain in বাংলা
              </Button>
              {interview.generating && (
                <Button variant="danger" size="sm" onClick={() => api.cancelInterviewAnswer()}>
                  Cancel Stream
                </Button>
              )}
            </div>

            {/* Mode-Specific Details */}
            {(interview.active ? interview.display_mode : displayMode) !== "quick" && (
              <div className="grid gap-4 md:grid-cols-2 border-t border-border pt-4">
                {(bnExplain || activeTurn.answer_bengali) && (
                  <div className="rounded-xl border border-sky-500/25 bg-sky-500/5 p-3.5 space-y-1">
                    <div className="text-xs font-semibold text-sky-500">বাংলা ব্যাখ্যা (Bengali Explanation)</div>
                    <p className="text-sm text-fg leading-relaxed">{bnExplain || activeTurn.answer_bengali}</p>
                  </div>
                )}

                {activeTurn.technical_explanation && (
                  <div className="rounded-xl border border-border bg-surface-elevated/40 p-3.5 space-y-1">
                    <div className="text-xs font-semibold text-emerald-500">Technical Note</div>
                    <p className="text-xs text-fg leading-relaxed">{activeTurn.technical_explanation}</p>
                  </div>
                )}

                {activeTurn.keywords?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-semibold text-muted">Key Vocabulary & Technical Keywords</div>
                    <div className="flex flex-wrap gap-1.5">
                      {activeTurn.keywords.map((kw, i) => (
                        <Badge key={i} tone="emerald">{kw}</Badge>
                      ))}
                    </div>
                  </div>
                )}

                {activeTurn.follow_ups?.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-semibold text-muted">Likely Follow-Up Questions</div>
                    <ul className="list-disc pl-5 text-xs text-fg space-y-1">
                      {activeTurn.follow_ups.map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  </div>
                )}

                {(interview.active ? interview.display_mode : displayMode) === "star" &&
                  Object.keys(activeTurn.star_breakdown || {}).length > 0 && (
                    <div className="md:col-span-2 grid gap-2 sm:grid-cols-4">
                      {["situation", "task", "action", "result"].map((key) => (
                        <div key={key} className="rounded-xl border border-border bg-surface-elevated/40 p-3">
                          <div className="text-[11px] font-semibold uppercase text-emerald-500">{key}</div>
                          <p className="mt-1 text-xs text-fg">{activeTurn.star_breakdown[key] || "—"}</p>
                        </div>
                      ))}
                    </div>
                  )}
              </div>
            )}
          </>
        )}
      </Card>

      {/* Live Transcript Feed */}
      {(interview.live_transcript || interviewTurns.length > 0) && (
        <Card className="space-y-2">
          <div className="text-xs font-semibold text-muted">Live Interviewer Transcript</div>
          {interview.live_transcript && (
            <p className="text-sm text-fg bg-surface-elevated/60 rounded-xl px-3 py-2">{interview.live_transcript}</p>
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            {interviewTurns.slice(-6).map((t) => (
              <button
                key={t.id}
                onClick={() =>
                  useAppStore.setState((s) => ({ interview: { ...s.interview, current_turn: t } }))
                }
                className="rounded-lg border border-border bg-surface-elevated/40 px-2.5 py-1 text-xs text-muted hover:text-fg hover:border-emerald-500/40 cursor-pointer"
              >
                Q{t.turn_index}: {t.question_text.slice(0, 40)}...
              </button>
            ))}
          </div>
        </Card>
      )}

      {/* Optional Saved History */}
      {showHistory && (
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-fg">Saved Interview History</h3>
            <Button
              variant="danger"
              size="sm"
              disabled={history.length === 0}
              onClick={() => deleteAllMut.mutate()}
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete All
            </Button>
          </div>
          {history.length === 0 ? (
            <p className="text-xs text-muted py-4">No saved sessions (storage is OFF by default).</p>
          ) : (
            <div className="space-y-2">
              {history.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded-xl border border-border px-3 py-2 text-xs">
                  <div>
                    <div className="font-medium text-fg">{s.title}</div>
                    <div className="text-muted">{s.target_role} • {formatRelativeTime(s.started_at)}</div>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() =>
                      api.deleteInterviewSession(s.id).then(() => qc.invalidateQueries({ queryKey: ["interview-history"] }))
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Visible Compact Floating Assistant Card (transparent — never hides from screen sharing) */}
      {floatingOpen && (
        <div className="fixed bottom-5 left-5 z-40 w-80 rounded-2xl border border-emerald-500/40 bg-surface/95 p-4 shadow-2xl backdrop-blur space-y-2">
          <div className="flex items-center justify-between">
            <Badge tone="emerald">Interview Assistant</Badge>
            <button onClick={() => setFloatingOpen(false)} className="text-muted hover:text-fg">
              <X className="h-4 w-4" />
            </button>
          </div>
          <p className="text-xs text-muted line-clamp-2">
            {activeTurn?.question_text || "Listening for interviewer question..."}
          </p>
          <p className="text-sm font-medium text-fg line-clamp-4">
            {shownAnswer || "No active answer yet."}
          </p>
        </div>
      )}
    </div>
  );
}
