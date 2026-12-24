import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, RefreshCw, Volume2, Wand2 } from "lucide-react";
import { SignalFlowDiagram } from "@/components/audio/AudioWidgets";
import { Badge, Button, Card, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export function AudioDevicesPage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();

  const { data: devicesRes, refetch, isFetching } = useQuery({
    queryKey: ["audio-devices"],
    queryFn: api.getAudioDevices,
  });
  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
  });

  const [form, setForm] = useState({
    physical_mic_id: "",
    virtual_mic_output_id: "",
    headphones_output_id: "",
    loopback_input_id: "",
    input_gain: 1,
    outgoing_gain: 1,
    incoming_gain: 1,
    noise_suppression_enabled: true,
    agc_enabled: true,
    echo_guard_enabled: true,
    auto_reconnect_devices: true,
  });

  useEffect(() => {
    if (settings) {
      setForm({
        physical_mic_id: settings.physical_mic_id || "",
        virtual_mic_output_id: settings.virtual_mic_output_id || "",
        headphones_output_id: settings.headphones_output_id || "",
        loopback_input_id: settings.loopback_input_id || "",
        input_gain: settings.input_gain,
        outgoing_gain: settings.outgoing_gain,
        incoming_gain: settings.incoming_gain,
        noise_suppression_enabled: settings.noise_suppression_enabled,
        agc_enabled: settings.agc_enabled,
        echo_guard_enabled: settings.echo_guard_enabled,
        auto_reconnect_devices: settings.auto_reconnect_devices,
      });
    }
  }, [settings]);

  const saveMutation = useMutation({
    mutationFn: () =>
      api.updateSettings({
        ...form,
        physical_mic_id: form.physical_mic_id || null,
        virtual_mic_output_id: form.virtual_mic_output_id || null,
        headphones_output_id: form.headphones_output_id || null,
        loopback_input_id: form.loopback_input_id || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "Audio routing settings saved.");
    },
    onError: (e) => notify("error", String(e)),
  });

  const runTest = async (target: "mic" | "virtual_mic" | "headphones" | "loopback", device_id: string) => {
    try {
      const res = await api.testAudioDevice({ device_id: device_id || null, target, duration_sec: 1.2 });
      notify(res.ok ? "success" : "error", res.message);
    } catch (e) {
      notify("error", String(e));
    }
  };

  const applyRecommended = () => {
    const rec = devicesRes?.recommendation;
    if (!rec) return;
    setForm((f) => ({
      ...f,
      physical_mic_id: rec.physical_mic_id || f.physical_mic_id,
      virtual_mic_output_id: rec.virtual_mic_output_id || f.virtual_mic_output_id,
      headphones_output_id: rec.headphones_output_id || f.headphones_output_id,
      loopback_input_id: rec.loopback_input_id || f.loopback_input_id,
    }));
    notify("info", "Recommended routing applied. Click Save Changes to persist.");
  };

  const devices = devicesRes?.devices || [];
  const inputDevices = devices.filter((d) => d.is_input && !d.is_loopback);
  const outputDevices = devices.filter((d) => d.is_output);
  const loopbackDevices = devices.filter((d) => d.is_loopback || d.is_input);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Audio Devices & Routing Diagnostics"
        description="Configure your physical microphone, VB-CABLE virtual mic output, WASAPI loopback, and private headphones."
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => refetch()} disabled={isFetching}>
              <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
              Rescan Devices
            </Button>
            <Button variant="outline" onClick={applyRecommended}>
              <Wand2 className="h-4 w-4" />
              Auto-Select Recommended
            </Button>
            <Button onClick={() => saveMutation.mutate()}>Save Changes</Button>
          </div>
        }
      />

      {devicesRes && (
        <SignalFlowDiagram
          vbCableDetected={devicesRes.recommendation.vb_cable_detected}
          wasapiAvailable={devicesRes.recommendation.wasapi_available}
          isolationSafe={devicesRes.recommendation.isolation_safe}
        />
      )}

      {devicesRes?.recommendation.warnings.length ? (
        <Card className="space-y-2 border-amber-500/35 bg-amber-500/5">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-500">
            <AlertTriangle className="h-4 w-4" />
            Audio Setup Warnings
          </div>
          <ul className="list-disc pl-5 text-xs text-muted space-y-1">
            {devicesRes.recommendation.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </Card>
      ) : null}

      {/* Device Selectors */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-fg">1. Physical Microphone (Your Bengali Voice)</h3>
            <Button variant="secondary" size="sm" onClick={() => runTest("mic", form.physical_mic_id)}>
              Test Mic
            </Button>
          </div>
          <Select
            value={form.physical_mic_id}
            onChange={(e) => setForm({ ...form, physical_mic_id: e.target.value })}
          >
            <option value="">Default System Microphone</option>
            {inputDevices.map((d) => (
              <option key={d.id} value={d.id}>{d.name} ({d.host_api})</option>
            ))}
          </Select>
          <label className="flex items-center justify-between text-xs text-muted">
            <span>Input Gain</span>
            <span className="font-mono">{Math.round(form.input_gain * 100)}%</span>
          </label>
          <input
            type="range"
            min="0"
            max="2.5"
            step="0.05"
            value={form.input_gain}
            onChange={(e) => setForm({ ...form, input_gain: Number(e.target.value) })}
            className="w-full accent-emerald-500"
          />
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-fg">2. Virtual Microphone Output (VB-CABLE Input)</h3>
            <Button variant="secondary" size="sm" onClick={() => runTest("virtual_mic", form.virtual_mic_output_id)}>
              <Volume2 className="h-3.5 w-3.5" />
              Test Tone
            </Button>
          </div>
          <Select
            value={form.virtual_mic_output_id}
            onChange={(e) => setForm({ ...form, virtual_mic_output_id: e.target.value })}
          >
            <option value="">Select VB-CABLE Input...</option>
            {outputDevices.map((d) => (
              <option key={d.id} value={d.id}>{d.name} ({d.host_api})</option>
            ))}
          </Select>
          <label className="flex items-center justify-between text-xs text-muted">
            <span>Outgoing English Volume</span>
            <span className="font-mono">{Math.round(form.outgoing_gain * 100)}%</span>
          </label>
          <input
            type="range"
            min="0"
            max="2"
            step="0.05"
            value={form.outgoing_gain}
            onChange={(e) => setForm({ ...form, outgoing_gain: Number(e.target.value) })}
            className="w-full accent-emerald-500"
          />
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-fg">3. Incoming Meeting Audio (WASAPI Loopback)</h3>
            <Button variant="secondary" size="sm" onClick={() => runTest("loopback", form.loopback_input_id)}>
              Test Loopback
            </Button>
          </div>
          <Select
            value={form.loopback_input_id}
            onChange={(e) => setForm({ ...form, loopback_input_id: e.target.value })}
          >
            <option value="">Default Loopback Endpoint</option>
            {loopbackDevices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.is_loopback ? "[LOOPBACK] " : ""}{d.name} ({d.host_api})
              </option>
            ))}
          </Select>
          <p className="text-xs text-muted">Captures client English speech directly from Windows playback.</p>
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-fg">4. Private Headphones Output (Bengali Voice)</h3>
            <Button variant="secondary" size="sm" onClick={() => runTest("headphones", form.headphones_output_id)}>
              <Volume2 className="h-3.5 w-3.5" />
              Test Chime
            </Button>
          </div>
          <Select
            value={form.headphones_output_id}
            onChange={(e) => setForm({ ...form, headphones_output_id: e.target.value })}
          >
            <option value="">Default Headphones / Speakers</option>
            {outputDevices.map((d) => (
              <option key={d.id} value={d.id}>{d.name} ({d.host_api})</option>
            ))}
          </Select>
          <label className="flex items-center justify-between text-xs text-muted">
            <span>Incoming Bengali Volume</span>
            <span className="font-mono">{Math.round(form.incoming_gain * 100)}%</span>
          </label>
          <input
            type="range"
            min="0"
            max="2"
            step="0.05"
            value={form.incoming_gain}
            onChange={(e) => setForm({ ...form, incoming_gain: Number(e.target.value) })}
            className="w-full accent-sky-500"
          />
        </Card>
      </div>

      {/* DSP Options */}
      <Card className="grid gap-4 md:grid-cols-2">
        <Switch
          checked={form.noise_suppression_enabled}
          onCheckedChange={(v) => setForm({ ...form, noise_suppression_enabled: v })}
          label="Adaptive Noise Suppression"
          description="Attenuates fan noise and room hum before streaming to Gemini."
        />
        <Switch
          checked={form.agc_enabled}
          onCheckedChange={(v) => setForm({ ...form, agc_enabled: v })}
          label="Automatic Gain Control (AGC)"
          description="Normalizes microphone loudness with soft clipping protection."
        />
        <Switch
          checked={form.echo_guard_enabled}
          onCheckedChange={(v) => setForm({ ...form, echo_guard_enabled: v })}
          label="Echo & Feedback Loop Guard"
          description="Prevents Bengali headphone audio from being re-captured and translated."
        />
        <Switch
          checked={form.auto_reconnect_devices}
          onCheckedChange={(v) => setForm({ ...form, auto_reconnect_devices: v })}
          label="Automatic Device Reconnection"
          description="Resumes audio streams automatically if a headset reconnects."
        />
      </Card>

      {/* Endpoint Health Table */}
      <Card className="space-y-3 overflow-x-auto">
        <h3 className="text-sm font-semibold text-fg">Detected Audio Endpoints ({devices.length})</h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-border text-muted">
              <th className="py-2 pr-3">Device Name</th>
              <th className="py-2 pr-3">Host API</th>
              <th className="py-2 pr-3">Channels</th>
              <th className="py-2 pr-3">Sample Rate</th>
              <th className="py-2">Health</th>
            </tr>
          </thead>
          <tbody>
            {devices.map((d) => (
              <tr key={d.id} className="border-b border-border/50">
                <td className="py-2 pr-3 font-medium text-fg">
                  {d.name}
                  {d.is_virtual_cable && <Badge tone="emerald" className="ml-2">Virtual Cable</Badge>}
                  {d.is_loopback && <Badge tone="blue" className="ml-2">Loopback</Badge>}
                </td>
                <td className="py-2 pr-3 text-muted">{d.host_api}</td>
                <td className="py-2 pr-3 text-muted">In: {d.max_input_channels} / Out: {d.max_output_channels}</td>
                <td className="py-2 pr-3 font-mono text-muted">{d.default_sample_rate} Hz</td>
                <td className="py-2">
                  <Badge tone={d.health === "healthy" ? "emerald" : "amber"}>
                    <CheckCircle2 className="h-3 w-3" />
                    {d.health}
                  </Badge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
