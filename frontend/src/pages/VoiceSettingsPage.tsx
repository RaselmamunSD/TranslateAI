import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, Volume2 } from "lucide-react";
import { Badge, Button, Card, SectionHeader, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export function VoiceSettingsPage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const { data: voices = [] } = useQuery({ queryKey: ["voices"], queryFn: api.getVoices });
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });

  const [outgoingVoice, setOutgoingVoice] = useState("Kore");
  const [incomingVoice, setIncomingVoice] = useState("Zephyr");
  const [speed, setSpeed] = useState(1.0);

  useEffect(() => {
    if (settings) {
      setOutgoingVoice(settings.outgoing_voice);
      setIncomingVoice(settings.incoming_voice);
      setSpeed(settings.speech_speed);
    }
  }, [settings]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.updateSettings({
        outgoing_voice: outgoingVoice,
        incoming_voice: incomingVoice,
        speech_speed: speed,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "Voice settings updated.");
    },
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Voice Settings"
        description="Choose supported prebuilt Gemini Live voices and speaking pace for both directions."
        actions={<Button onClick={() => saveMut.mutate()}>Save Voice Profile</Button>}
      />

      <Card className="space-y-3">
        <div className="flex items-center justify-between text-sm">
          <span className="font-semibold text-fg">Speech Playback Speed</span>
          <span className="font-mono text-emerald-500">{speed.toFixed(2)}×</span>
        </div>
        <input
          type="range"
          min="0.75"
          max="1.5"
          step="0.05"
          value={speed}
          onChange={(e) => setSpeed(Number(e.target.value))}
          className="w-full accent-emerald-500"
        />
        <div className="flex justify-between text-[11px] text-muted">
          <span>0.75× Slower (Clearer)</span>
          <span>1.0× Natural</span>
          <span>1.5× Faster</span>
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {voices.map((v) => {
          const isOut = outgoingVoice === v.name;
          const isIn = incomingVoice === v.name;
          return (
            <Card key={v.name} className={`space-y-3 ${isOut || isIn ? "border-emerald-500/40" : ""}`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <Volume2 className="h-4 w-4 text-emerald-500" />
                    <span className="text-sm font-semibold text-fg">{v.name}</span>
                    <Badge tone="neutral">{v.style}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted">{v.description}</p>
                </div>
              </div>
              <div className="flex items-center justify-between gap-2 pt-1">
                <span className="text-[11px] text-muted">Best for: {v.recommended_for}</span>
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    variant={isOut ? "primary" : "secondary"}
                    onClick={() => setOutgoingVoice(v.name)}
                  >
                    {isOut ? "Outgoing ✓" : "Set Outgoing"}
                  </Button>
                  <Button
                    size="sm"
                    variant={isIn ? "primary" : "outline"}
                    onClick={() => setIncomingVoice(v.name)}
                  >
                    {isIn ? "Incoming ✓" : "Set Incoming"}
                  </Button>
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      <Card className="border-border bg-surface-elevated/40 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-fg">
          <ShieldCheck className="h-4 w-4 text-emerald-500" />
          Ethical Voice Policy
        </div>
        <Switch
          checked={false}
          disabled
          onCheckedChange={() => {}}
          label="Voice Cloning (Disabled by Default)"
          description="LinguaBridge AI uses only official prebuilt Gemini voices and prohibits unauthorized voice impersonation."
        />
      </Card>
    </div>
  );
}
