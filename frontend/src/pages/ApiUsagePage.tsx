import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, ShieldCheck, Trash2, Zap } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export function ApiUsagePage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const { data: usage } = useQuery({ queryKey: ["usage"], queryFn: api.getUsage });

  const [apiKeyInput, setApiKeyInput] = useState("");
  const [liveModel, setLiveModel] = useState("gemini-4-live");
  const [textModel, setTextModel] = useState("gemini-2.5-flash");
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    if (settings) {
      setLiveModel(settings.live_model);
      setTextModel(settings.text_model);
    }
  }, [settings]);

  const saveKeyMut = useMutation({
    mutationFn: () => api.saveGeminiKey(apiKeyInput.trim()),
    onSuccess: () => {
      setApiKeyInput("");
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "Gemini API key encrypted and stored on the local backend.");
    },
    onError: (e) => notify("error", e instanceof Error ? e.message : String(e)),
  });

  const clearKeyMut = useMutation({
    mutationFn: api.clearGeminiKey,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("info", "Stored Gemini API key cleared.");
    },
  });

  const saveModelsMut = useMutation({
    mutationFn: () => api.updateSettings({ live_model: liveModel.trim(), text_model: textModel.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "Model configuration saved.");
    },
  });

  const testMut = useMutation({
    mutationFn: api.testGemini,
    onSuccess: (res) => {
      setTestResult({ ok: res.ok, message: res.message });
      notify(res.ok ? "success" : "warning", res.message);
    },
    onError: (e) => notify("error", String(e)),
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Gemini API & Usage"
        description="Server-side API key management, configurable Gemini Live models, and token usage estimates."
      />

      {/* API Key Vault */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-emerald-500" />
            <h2 className="text-sm font-semibold text-fg">Server-Side Gemini API Key</h2>
          </div>
          <Badge tone={settings?.gemini_key_configured ? "emerald" : "amber"}>
            {settings?.gemini_key_configured
              ? `Configured (${settings.gemini_key_hint} • ${settings.gemini_key_source})`
              : "Not Configured"}
          </Badge>
        </div>

        <p className="text-xs text-muted flex items-center gap-1.5">
          <ShieldCheck className="h-4 w-4 text-emerald-500 shrink-0" />
          Keys are encrypted at rest inside the Python backend and are NEVER exposed to React or Electron renderer code.
        </p>

        <div className="flex flex-wrap gap-2">
          <Input
            type="password"
            className="flex-1 min-w-[240px]"
            value={apiKeyInput}
            onChange={(e) => setApiKeyInput(e.target.value)}
            placeholder="Paste your Google AI Studio GEMINI_API_KEY..."
          />
          <Button disabled={apiKeyInput.trim().length < 10} onClick={() => saveKeyMut.mutate()}>
            Save Securely
          </Button>
          <Button variant="secondary" onClick={() => testMut.mutate()} disabled={testMut.isPending}>
            <Zap className="h-4 w-4" />
            {testMut.isPending ? "Testing..." : "Test Connection"}
          </Button>
          {settings?.gemini_key_source === "stored" && (
            <Button variant="danger" size="icon" onClick={() => clearKeyMut.mutate()} title="Remove stored key">
              <Trash2 className="h-4 w-4" />
            </Button>
          )}
        </div>

        {testResult && (
          <div
            className={`rounded-xl border px-3.5 py-2.5 text-xs ${
              testResult.ok
                ? "border-emerald-500/35 bg-emerald-500/5 text-emerald-500"
                : "border-amber-500/35 bg-amber-500/5 text-amber-500"
            }`}
          >
            <CheckCircle2 className="inline h-3.5 w-3.5 mr-1.5" />
            {testResult.message}
          </div>
        )}
      </Card>

      {/* Configurable Model Names */}
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-fg">Configurable Model Selection</h2>
          <Button size="sm" onClick={() => saveModelsMut.mutate()}>Save Models</Button>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Live Audio Model (GEMINI_LIVE_MODEL)</label>
            <Input value={liveModel} onChange={(e) => setLiveModel(e.target.value)} placeholder="gemini-4-live" />
            <p className="mt-1 text-[11px] text-muted">e.g. gemini-4-live, gemini-live-1, gemini-4-live-translate</p>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Text Fallback Model (GEMINI_TEXT_MODEL)</label>
            <Input value={textModel} onChange={(e) => setTextModel(e.target.value)} placeholder="gemini-2.5-flash" />
            <p className="mt-1 text-[11px] text-muted">Used for fallback translation, grammar polish, and summaries.</p>
          </div>
        </div>
      </Card>

      {/* Usage Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <div className="text-xs text-muted">Total Input Tokens</div>
          <div className="mt-1 font-mono text-2xl font-bold text-fg">
            {(usage?.total_input_tokens ?? 0).toLocaleString()}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-muted">Total Output Tokens</div>
          <div className="mt-1 font-mono text-2xl font-bold text-fg">
            {(usage?.total_output_tokens ?? 0).toLocaleString()}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-muted">Saved Meetings</div>
          <div className="mt-1 font-mono text-2xl font-bold text-fg">{usage?.session_count ?? 0}</div>
        </Card>
        <Card>
          <div className="text-xs text-muted">Estimated Cost (Informational)</div>
          <div className="mt-1 font-mono text-2xl font-bold text-emerald-500">
            ${(usage?.total_estimated_cost_usd ?? 0).toFixed(4)}
          </div>
        </Card>
      </div>
    </div>
  );
}
