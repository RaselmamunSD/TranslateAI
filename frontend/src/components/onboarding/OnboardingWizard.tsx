import { useState } from "react";
import { CheckCircle2, Headphones, KeyRound, ShieldCheck, Sparkles, X } from "lucide-react";
import { Button, Card } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export function OnboardingWizard({ onComplete }: { onComplete: () => void }) {
  const [step, setStep] = useState(0);
  const { notify } = useAppStore();

  const steps = [
    {
      icon: Sparkles,
      title: "Welcome to LinguaBridge AI",
      body: "Speak Bengali naturally into your microphone while international clients hear fluent professional English — and hear their English replies privately in Bengali through your headphones. No client software required.",
    },
    {
      icon: Headphones,
      title: "Windows Audio Routing (VB-CABLE + WASAPI)",
      body: "Install VB-CABLE once on Windows. Inside Zoom, Google Meet, Microsoft Teams, Upwork, or Fiverr meetings, select 'CABLE Output' as your Microphone and keep your wired headphones as Speaker.",
    },
    {
      icon: KeyRound,
      title: "Secure Server-Side Gemini API Key",
      body: "Your Gemini API key stays strictly inside the local Python backend (or .env) — it is never bundled into React or Electron renderer code. You can configure and test it on the API & Usage page.",
    },
    {
      icon: ShieldCheck,
      title: "Privacy & Consent First",
      body: "Persistent transcript storage, meeting recording, and voice cloning are all disabled by default. Always disclose AI translation when appropriate and obtain consent before saving transcripts.",
    },
  ];

  const current = steps[step];
  const Icon = current.icon;

  const finish = async () => {
    try {
      await api.updateSettings({ onboarding_completed: true });
    } catch {
      /* ignore if backend offline */
    }
    notify("success", "Setup assistant completed!");
    onComplete();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm">
      <Card className="w-full max-w-lg space-y-5 border-emerald-500/30">
        <div className="flex items-start justify-between">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-500">
            <Icon className="h-5 w-5" />
          </div>
          <button onClick={finish} className="text-muted hover:text-fg" aria-label="Skip setup">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2">
          <div className="text-xs font-medium text-emerald-500">
            First-Run Setup Assistant • Step {step + 1} of {steps.length}
          </div>
          <h2 className="text-xl font-semibold text-fg">{current.title}</h2>
          <p className="text-sm text-muted leading-relaxed">{current.body}</p>
        </div>

        <div className="flex gap-1.5">
          {steps.map((_, i) => (
            <div
              key={i}
              className={`h-1.5 flex-1 rounded-full transition-colors ${i <= step ? "bg-emerald-500" : "bg-border"}`}
            />
          ))}
        </div>

        <div className="flex items-center justify-between pt-1">
          <Button variant="ghost" onClick={finish}>
            Skip
          </Button>
          <div className="flex gap-2">
            {step > 0 && (
              <Button variant="secondary" onClick={() => setStep(step - 1)}>
                Back
              </Button>
            )}
            {step < steps.length - 1 ? (
              <Button onClick={() => setStep(step + 1)}>Next</Button>
            ) : (
              <Button onClick={finish}>
                <CheckCircle2 className="h-4 w-4" />
                Get Started
              </Button>
            )}
          </div>
        </div>
      </Card>
    </div>
  );
}
