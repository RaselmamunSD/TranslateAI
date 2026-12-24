import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Info } from "lucide-react";
import { Badge, Card, SectionHeader } from "@/components/ui/primitives";
import { api } from "@/lib/api";

const GUIDES = [
  {
    name: "Upwork Built-in Meetings",
    badge: "Audio Routing",
    note: "Not an official Upwork integration — operates via Windows audio device selection.",
    steps: [
      "Open the Upwork call screen in Chrome/Edge or the Upwork desktop app.",
      "Click the call Audio Settings gear icon.",
      "Set Microphone to 'CABLE Output (VB-Audio Virtual Cable)'.",
      "Set Speaker to your wired headphones (NOT CABLE Input).",
      "Allow browser microphone permissions and keep LinguaBridge AI running.",
    ],
  },
  {
    name: "Upwork Zoom Meetings",
    badge: "Zoom Desktop / Web",
    note: "Uses standard Zoom microphone and speaker settings launched from Upwork.",
    steps: [
      "Join the Upwork Zoom meeting normally.",
      "Click the arrow next to Mute → Select a Microphone → 'CABLE Output (VB-Audio Virtual Cable)'.",
      "Select a Speaker → Your wired headphones.",
      "Disable Zoom's 'Automatically adjust microphone volume' to keep TTS volume steady.",
    ],
  },
  {
    name: "Fiverr Zoom Meetings",
    badge: "Zoom Desktop / Web",
    note: "Uses standard Zoom audio routing. No Fiverr API or client install required.",
    steps: [
      "Launch the Zoom call from your Fiverr order/inbox.",
      "In Zoom Settings → Audio, choose 'CABLE Output' as Microphone.",
      "Set Speaker to your wired headphones.",
      "Inform the client briefly that you are using live AI interpretation if appropriate.",
    ],
  },
  {
    name: "Google Meet",
    badge: "Browser Audio",
    note: "Recommended on Chrome or Edge for clean device labeling.",
    steps: [
      "Open Google Meet → Settings (⋮) → Audio.",
      "Microphone: select 'CABLE Output (VB-Audio Virtual Cable)'.",
      "Speakers: select your wired headphones.",
      "Turn off Meet's aggressive Noise Cancellation so translated Gemini speech isn't clipped.",
    ],
  },
  {
    name: "Microsoft Teams",
    badge: "Desktop / Web",
    note: "Works with personal and client-hosted Teams meetings.",
    steps: [
      "In Teams, open Settings → Devices.",
      "Microphone: select 'CABLE Output (VB-Audio Virtual Cable)'.",
      "Speaker: select your wired headphones.",
      "Set Noise Suppression to 'Low' or 'Off' so clean translated English voice stays natural.",
    ],
  },
  {
    name: "Standard Zoom & Discord",
    badge: "Universal Routing",
    note: "Compatible with any app that exposes selectable Microphone & Speaker dropdowns.",
    steps: [
      "Discord: User Settings → Voice & Video → Input Device: 'CABLE Output', Output Device: Headphones.",
      "Disable Krisp / Echo Cancellation in Discord for cleanest outgoing English voice.",
      "In LinguaBridge AI, verify the Signal Flow Diagnostic screen shows 'Isolation Safe'.",
    ],
  },
];

export function PlatformGuidesPage() {
  const { data: devicesData } = useQuery({
    queryKey: ["audio-devices"],
    queryFn: api.getAudioDevices,
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Platform Setup Guides"
        description="Step-by-step local audio routing instructions for Upwork, Fiverr, Zoom, Google Meet, Microsoft Teams, and Discord."
      />

      {devicesData && (
        <Card className="border-emerald-500/30 bg-emerald-500/5 space-y-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-500">
            <CheckCircle2 className="h-4 w-4" />
            Recommended Settings Detected for This Computer
          </div>
          <p className="text-xs text-fg">
            • {devicesData.recommendation.meeting_app_mic_instruction}
          </p>
          <p className="text-xs text-fg">
            • {devicesData.recommendation.meeting_app_speaker_instruction}
          </p>
          <p className="text-[11px] text-muted pt-1 flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 shrink-0" />
            Compatibility is achieved purely through local OS audio devices. Do not bypass platform recording or security rules.
          </p>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {GUIDES.map((g) => (
          <Card key={g.name} className="space-y-3">
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-sm font-semibold text-fg">{g.name}</h3>
              <Badge tone="neutral">{g.badge}</Badge>
            </div>
            <p className="text-[11px] text-muted">{g.note}</p>
            <ol className="list-decimal pl-5 space-y-1.5 text-xs text-fg">
              {g.steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          </Card>
        ))}
      </div>
    </div>
  );
}
