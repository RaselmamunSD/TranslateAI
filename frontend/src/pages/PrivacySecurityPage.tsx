import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, Trash2 } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { formatRelativeTime } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function PrivacySecurityPage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const { data: logs = [] } = useQuery({ queryKey: ["consent-logs"], queryFn: api.getConsentLogs });

  const [storeDefault, setStoreDefault] = useState(false);
  const [recordDefault, setRecordDefault] = useState(false);
  const [previewSensitive, setPreviewSensitive] = useState(true);
  const [warnNumbers, setWarnNumbers] = useState(true);
  const [consentReminder, setConsentReminder] = useState(true);
  const [retentionDays, setRetentionDays] = useState(30);

  useEffect(() => {
    if (settings) {
      setStoreDefault(settings.store_transcripts_by_default);
      setRecordDefault(settings.record_audio_by_default);
      setPreviewSensitive(settings.preview_sensitive_info);
      setWarnNumbers(settings.warn_uncertain_numbers);
      setConsentReminder(settings.require_client_consent_reminder);
      setRetentionDays(settings.retention_days);
    }
  }, [settings]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.updateSettings({
        store_transcripts_by_default: storeDefault,
        record_audio_by_default: recordDefault,
        preview_sensitive_info: previewSensitive,
        warn_uncertain_numbers: warnNumbers,
        require_client_consent_reminder: consentReminder,
        retention_days: retentionDays,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "Privacy & security settings saved.");
    },
  });

  const wipeMut = useMutation({
    mutationFn: api.wipeAllData,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["consent-logs"] });
      qc.invalidateQueries({ queryKey: ["meetings"] });
      qc.invalidateQueries({ queryKey: ["usage"] });
      notify("success", "All local session data, transcripts, and usage logs wiped.");
    },
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Privacy & Security"
        description="Privacy-by-default controls, sensitive information gates, consent audit logs, and full data erasure."
        actions={<Button onClick={() => saveMut.mutate()}>Save Privacy Settings</Button>}
      />

      <Card className="space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-fg">
          <ShieldCheck className="h-4 w-4 text-emerald-500" />
          Data Handling & Safety Guardrails
        </div>
        <Switch
          checked={storeDefault}
          onCheckedChange={setStoreDefault}
          label="Store transcripts persistently by default"
          description="Keep OFF to ensure conversations stay ephemeral in RAM only."
        />
        <Switch
          checked={recordDefault}
          onCheckedChange={setRecordDefault}
          label="Audio recording (disabled by default)"
          description="Raw audio is never logged or recorded in the background."
        />
        <Switch
          checked={previewSensitive}
          onCheckedChange={setPreviewSensitive}
          label="Preview sensitive info & commitments before delivery"
          description="Requires manual confirmation for emails, bank details, prices, refunds, or contract agreements."
        />
        <Switch
          checked={warnNumbers}
          onCheckedChange={setWarnNumbers}
          label="Warn on uncertain important numbers"
          description="Highlights mismatches between Bengali and English numbers, prices, and dates."
        />
        <Switch
          checked={consentReminder}
          onCheckedChange={setConsentReminder}
          label="Show client consent reminder before meetings"
          description="Encourages transparent AI translation disclosure."
        />
        <div className="max-w-xs pt-1">
          <label className="mb-1 block text-xs font-medium text-muted">Data Retention Period (days)</label>
          <Input
            type="number"
            min={1}
            max={365}
            value={retentionDays}
            onChange={(e) => setRetentionDays(Number(e.target.value))}
          />
        </div>
      </Card>

      <Card className="border-rose-500/30 bg-rose-500/5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-sm font-semibold text-rose-500">Danger Zone — Permanent Data Erasure</h3>
          <p className="text-xs text-muted">
            Deletes all saved meetings, transcripts, usage history, and consent audit records from the local database.
          </p>
        </div>
        <Button
          variant="danger"
          onClick={() => {
            if (window.confirm("Permanently erase all stored LinguaBridge AI meeting data?")) {
              wipeMut.mutate();
            }
          }}
        >
          <Trash2 className="h-4 w-4" />
          Erase All Data
        </Button>
      </Card>

      <Card className="space-y-3 overflow-x-auto">
        <h3 className="text-sm font-semibold text-fg">Recent Consent Audit Log</h3>
        {logs.length === 0 ? (
          <p className="text-xs text-muted py-4">No consent events logged yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border text-muted">
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Event</th>
                <th className="py-2 pr-3">Scope</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id} className="border-b border-border/50">
                  <td className="py-2 pr-3 text-muted">{formatRelativeTime(l.created_at)}</td>
                  <td className="py-2 pr-3 font-medium text-fg">{l.event_type}</td>
                  <td className="py-2 pr-3 text-muted">{l.scope}</td>
                  <td className="py-2 pr-3">
                    <Badge tone={l.granted === "granted" ? "emerald" : "rose"}>{l.granted}</Badge>
                  </td>
                  <td className="py-2 text-muted">{l.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
