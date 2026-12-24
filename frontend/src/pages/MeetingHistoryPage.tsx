import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Search, Sparkles, Trash2 } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { formatDuration, formatRelativeTime, PLATFORM_LABELS } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function MeetingHistoryPage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const [search, setSearch] = useState("");
  const [platform, setPlatform] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { data: meetings = [] } = useQuery({
    queryKey: ["meetings", search, platform],
    queryFn: () => api.listMeetings(search, platform),
  });

  const { data: detail } = useQuery({
    queryKey: ["meeting-detail", selectedId],
    queryFn: () => api.getMeeting(selectedId!),
    enabled: Boolean(selectedId),
  });

  const deleteOne = useMutation({
    mutationFn: api.deleteMeeting,
    onSuccess: () => {
      setSelectedId(null);
      qc.invalidateQueries({ queryKey: ["meetings"] });
      notify("success", "Meeting deleted.");
    },
  });

  const deleteAll = useMutation({
    mutationFn: api.deleteAllMeetings,
    onSuccess: () => {
      setSelectedId(null);
      qc.invalidateQueries({ queryKey: ["meetings"] });
      notify("success", "All meeting history deleted.");
    },
  });

  const summaryMut = useMutation({
    mutationFn: api.generateSummary,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["meeting-detail", selectedId] });
      notify("success", "AI meeting summary generated.");
    },
    onError: (e) => notify("error", e instanceof Error ? e.message : String(e)),
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Meeting History"
        description="Opt-in saved sessions, search, consent-gated AI summaries, and TXT/Markdown/PDF/DOCX transcript export."
        actions={
          <Button
            variant="danger"
            size="sm"
            disabled={meetings.length === 0}
            onClick={() => {
              if (window.confirm("Permanently delete ALL saved meeting history and transcripts?")) {
                deleteAll.mutate();
              }
            }}
          >
            <Trash2 className="h-4 w-4" />
            Delete All Data
          </Button>
        }
      />

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted" />
          <Input
            className="pl-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search meeting title or summary..."
          />
        </div>
        <Select className="w-48" value={platform} onChange={(e) => setPlatform(e.target.value)}>
          <option value="all">All Platforms</option>
          {Object.entries(PLATFORM_LABELS).map(([k, label]) => (
            <option key={k} value={k}>{label}</option>
          ))}
        </Select>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="space-y-2 lg:col-span-1 max-h-[580px] overflow-y-auto">
          {meetings.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted">
              No saved sessions yet. Enable transcript storage when starting a meeting to record history.
            </p>
          ) : (
            meetings.map((m) => (
              <button
                key={m.id}
                onClick={() => setSelectedId(m.id)}
                className={`w-full rounded-xl border p-3 text-left transition cursor-pointer ${
                  selectedId === m.id
                    ? "border-emerald-500/50 bg-emerald-500/8"
                    : "border-border bg-surface-elevated/40 hover:border-border"
                }`}
              >
                <div className="truncate text-sm font-medium text-fg">{m.title}</div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-muted">
                  <span>{PLATFORM_LABELS[m.platform] || m.platform}</span>
                  <span>{formatDuration(m.duration_seconds)}</span>
                </div>
                <div className="mt-0.5 text-[11px] text-muted">{formatRelativeTime(m.started_at)}</div>
              </button>
            ))
          )}
        </Card>

        <Card className="lg:col-span-2 space-y-4">
          {!detail ? (
            <div className="flex h-64 items-center justify-center text-sm text-muted">
              Select a meeting from the list to inspect transcripts, generate a summary, or export.
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-4">
                <div>
                  <h2 className="text-lg font-semibold text-fg">{detail.title}</h2>
                  <p className="text-xs text-muted">
                    {PLATFORM_LABELS[detail.platform] || detail.platform} • {formatRelativeTime(detail.started_at)} •{" "}
                    {formatDuration(detail.duration_seconds)}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button variant="secondary" size="sm" onClick={() => summaryMut.mutate(detail.id)}>
                    <Sparkles className="h-3.5 w-3.5" />
                    Generate Summary
                  </Button>
                  <Button variant="danger" size="sm" onClick={() => deleteOne.mutate(detail.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </Button>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-muted mr-1">Export Transcript:</span>
                {(["txt", "md", "pdf", "docx"] as const).map((fmt) => (
                  <a key={fmt} href={api.exportMeetingUrl(detail.id, fmt)} download>
                    <Button variant="outline" size="sm">
                      <Download className="h-3.5 w-3.5" />
                      {fmt.toUpperCase()}
                    </Button>
                  </a>
                ))}
              </div>

              {detail.summary_text && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 space-y-2">
                  <div className="text-xs font-semibold text-emerald-500">Meeting Summary</div>
                  <p className="text-sm text-fg">{detail.summary_text}</p>
                  {detail.action_items.length > 0 && (
                    <ul className="list-disc pl-5 text-xs text-muted space-y-1">
                      {detail.action_items.map((a, i) => <li key={i}>{a}</li>)}
                    </ul>
                  )}
                  {detail.extracted_terms.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {detail.extracted_terms.map((term, i) => (
                        <Badge key={i} tone="neutral">{term}</Badge>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {(detail.transcripts || []).length === 0 ? (
                  <p className="text-xs text-muted py-6 text-center">No transcript lines stored for this session.</p>
                ) : (
                  detail.transcripts!.map((entry) => (
                    <div key={entry.id} className="rounded-xl border border-border bg-surface-elevated/50 p-3 text-xs space-y-1">
                      <Badge tone={entry.speaker === "user" ? "emerald" : "blue"}>
                        {entry.speaker === "user" ? "You (BN→EN)" : "Client (EN→BN)"}
                      </Badge>
                      <div className="text-muted">{entry.source_text}</div>
                      <div className="font-medium text-fg">{entry.corrected_text || entry.translated_text}</div>
                    </div>
                  ))
                )}
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
