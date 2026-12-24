import { AlertCircle, CheckCircle2, Keyboard, Wrench } from "lucide-react";
import { Card, SectionHeader } from "@/components/ui/primitives";

const FAQS = [
  {
    q: "Client cannot hear the translated English voice",
    a: "Verify VB-CABLE is installed on Windows. In LinguaBridge AI → Audio Devices, set 'Virtual Microphone Output' to 'CABLE Input'. In Zoom/Meet/Teams/Upwork, set Microphone to 'CABLE Output'. Click Test Tone on the Audio Devices page and check the meeting app's mic meter.",
  },
  {
    q: "I hear my own Bengali voice translated repeatedly (feedback loop)",
    a: "Make sure Physical Microphone is your real headset/desk mic (never CABLE Output), and Loopback captures your speakers/headphones (never CABLE Input). Keep Echo & Feedback Loop Guard enabled.",
  },
  {
    q: "Bluetooth headset sounds muffled or has high delay",
    a: "Windows switches Bluetooth headsets into low-bandwidth Hands-Free mode when the mic is active. Wired headphones or a USB headset give dramatically lower latency and cleaner audio.",
  },
  {
    q: "Gemini Live API fails to connect",
    a: "Check your GEMINI_API_KEY in API & Usage, click Test Connection, and confirm the configured model ID (GEMINI_LIVE_MODEL) is available in your Google AI Studio account.",
  },
  {
    q: "Backend shows 'Offline'",
    a: "Ensure the Python FastAPI server is running on http://127.0.0.1:8765 (or launch via Electron desktop app which auto-starts it).",
  },
];

const SHORTCUTS = [
  { keys: "Ctrl + Shift + M", desc: "Mute / unmute outgoing English translated voice" },
  { keys: "Ctrl + Shift + P", desc: "Pause / resume active live translation" },
  { keys: "Hold Space", desc: "Push-to-talk (when Push-to-Talk mode is active)" },
];

export function HelpTroubleshootingPage() {
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Help & Troubleshooting"
        description="Quick fixes for Windows audio routing, VB-CABLE, feedback loops, and Gemini Live connectivity."
      />

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-fg">
            <Keyboard className="h-4 w-4 text-emerald-500" />
            Keyboard Shortcuts
          </div>
          <div className="space-y-2">
            {SHORTCUTS.map((s) => (
              <div key={s.keys} className="flex items-center justify-between gap-2 text-xs">
                <span className="text-muted">{s.desc}</span>
                <kbd className="rounded-lg border border-border bg-surface-elevated px-2 py-1 font-mono text-[11px] text-fg shrink-0">
                  {s.keys}
                </kbd>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-fg">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            Pre-Meeting Checklist
          </div>
          <ul className="list-disc pl-5 space-y-1.5 text-xs text-muted">
            <li>Wired headphones plugged in & selected for private Bengali audio.</li>
            <li>VB-CABLE Output selected as Microphone inside Zoom/Meet/Teams.</li>
            <li>Gemini API Test Connection passed on API & Usage page.</li>
            <li>Client informed of AI translation (recommended).</li>
            <li>Technical glossary loaded for project-specific names & stack terms.</li>
          </ul>
        </Card>
      </div>

      <Card className="space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-fg">
          <Wrench className="h-4 w-4 text-emerald-500" />
          Common Issues & Solutions
        </div>
        <div className="space-y-3">
          {FAQS.map((item, i) => (
            <div key={i} className="rounded-xl border border-border bg-surface-elevated/40 p-4 space-y-1">
              <div className="flex items-center gap-2 text-sm font-medium text-fg">
                <AlertCircle className="h-4 w-4 text-amber-500 shrink-0" />
                {item.q}
              </div>
              <p className="text-xs text-muted leading-relaxed pl-6">{item.a}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
