import { ArrowRight, Headphones, Mic, ShieldCheck, Sparkles, Speaker, Video } from "lucide-react";
import { Badge, Card } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { AudioLevelSample } from "@/types";

export function LevelMeter({
  label,
  sample,
  accent = "emerald",
}: {
  label: string;
  sample?: AudioLevelSample;
  accent?: "emerald" | "sky";
}) {
  const pct = Math.min(100, Math.round((sample?.rms ?? 0) * 260));
  const barColor = sample?.clipped
    ? "bg-rose-500"
    : accent === "emerald"
      ? "bg-emerald-500"
      : "bg-sky-500";
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-fg flex items-center gap-1.5">
          <span
            className={cn(
              "h-2 w-2 rounded-full transition-colors",
              sample?.is_speech ? "bg-emerald-500 animate-pulse" : "bg-border",
            )}
          />
          {label}
        </span>
        <span className="font-mono text-muted">
          {sample ? `${sample.dbfs.toFixed(0)} dBFS` : "-96 dBFS"}
        </span>
      </div>
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-elevated">
        <div
          className={cn("h-full rounded-full transition-all duration-75", barColor)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function SignalFlowDiagram({
  vbCableDetected,
  wasapiAvailable,
  isolationSafe,
}: {
  vbCableDetected: boolean;
  wasapiAvailable: boolean;
  isolationSafe: boolean;
}) {
  const Node = ({
    icon: Icon,
    title,
    subtitle,
    tone = "neutral",
  }: {
    icon: typeof Mic;
    title: string;
    subtitle: string;
    tone?: "emerald" | "sky" | "amber" | "neutral";
  }) => {
    const borderTone = {
      emerald: "border-emerald-500/35 bg-emerald-500/5",
      sky: "border-sky-500/35 bg-sky-500/5",
      amber: "border-amber-500/35 bg-amber-500/5",
      neutral: "border-border bg-surface-elevated/60",
    }[tone];
    return (
      <div className={cn("flex flex-col items-center rounded-xl border px-3 py-2.5 text-center min-w-[116px]", borderTone)}>
        <Icon className="h-4 w-4 text-fg mb-1" />
        <div className="text-xs font-semibold text-fg leading-tight">{title}</div>
        <div className="text-[10px] text-muted mt-0.5 leading-tight">{subtitle}</div>
      </div>
    );
  };

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-fg">Isolated Audio Signal Flow Diagnostics</h3>
          <p className="text-xs text-muted">
            Outgoing and incoming streams stay strictly isolated to prevent echo and feedback loops.
          </p>
        </div>
        <Badge tone={isolationSafe ? "emerald" : "rose"}>
          <ShieldCheck className="h-3.5 w-3.5" />
          {isolationSafe ? "Isolation Safe" : "Routing Warning"}
        </Badge>
      </div>

      {/* Outgoing Direction */}
      <div className="space-y-1.5">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-500">
          Outgoing Direction (You → International Client)
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Node icon={Mic} title="Physical Mic" subtitle="Bengali Input" tone="emerald" />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node icon={Sparkles} title="Gemini Live" subtitle="BN → EN (16k/24k)" tone="emerald" />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node
            icon={Speaker}
            title="VB-CABLE"
            subtitle={vbCableDetected ? "Detected" : "Install Driver"}
            tone={vbCableDetected ? "emerald" : "amber"}
          />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node icon={Video} title="Meeting App" subtitle="Zoom / Meet / Teams" />
        </div>
      </div>

      {/* Incoming Direction */}
      <div className="space-y-1.5">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-sky-500">
          Incoming Direction (Client → Your Private Headphones)
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Node icon={Video} title="Meeting App" subtitle="English Audio" />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node
            icon={Speaker}
            title="WASAPI Loopback"
            subtitle={wasapiAvailable ? "Native Active" : "Fallback Mode"}
            tone={wasapiAvailable ? "sky" : "amber"}
          />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node icon={Sparkles} title="Gemini Live" subtitle="EN → BN (Private)" tone="sky" />
          <ArrowRight className="h-4 w-4 text-muted shrink-0" />
          <Node icon={Headphones} title="Headphones" subtitle="Never Sent to Mic" tone="sky" />
        </div>
      </div>
    </Card>
  );
}
