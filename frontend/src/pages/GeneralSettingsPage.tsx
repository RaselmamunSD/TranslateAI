import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { Button, Card, Input, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { MODE_LABELS, TONE_LABELS } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function GeneralSettingsPage() {
  const qc = useQueryClient();
  const { theme, setTheme, language, setLanguage, setShowOnboarding, notify } = useAppStore();
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });

  const [defaultMode, setDefaultMode] = useState("bidirectional");
  const [style, setStyle] = useState("professional");
  const [improveGrammar, setImproveGrammar] = useState(true);
  const [mixLang, setMixLang] = useState(true);
  const [autoDelivery, setAutoDelivery] = useState(true);
  const [vadMode, setVadMode] = useState<"auto" | "push_to_talk">("auto");
  const [pttKey, setPttKey] = useState("Space");

  useEffect(() => {
    if (settings) {
      setDefaultMode(settings.default_mode);
      setStyle(settings.communication_style);
      setImproveGrammar(settings.improve_grammar);
      setMixLang(settings.mix_language_support);
      setAutoDelivery(settings.auto_delivery_enabled);
      setVadMode(settings.vad_mode);
      setPttKey(settings.push_to_talk_key);
    }
  }, [settings]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.updateSettings({
        default_mode: defaultMode,
        communication_style: style,
        improve_grammar: improveGrammar,
        mix_language_support: mixLang,
        auto_delivery_enabled: autoDelivery,
        vad_mode: vadMode,
        push_to_talk_key: pttKey,
        ui_language: language,
        theme,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      notify("success", "General preferences saved.");
    },
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="General Settings"
        description="Appearance, interface language (English / Bangla), default translation behavior, and keyboard shortcuts."
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setShowOnboarding(true)}>
              <Sparkles className="h-4 w-4" />
              Run Setup Wizard
            </Button>
            <Button onClick={() => saveMut.mutate()}>Save Preferences</Button>
          </div>
        }
      />

      <div className="grid gap-5 md:grid-cols-2">
        <Card className="space-y-4">
          <h3 className="text-sm font-semibold text-fg">Interface & Localization</h3>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Interface Language</label>
            <Select value={language} onChange={(e) => setLanguage(e.target.value as "en" | "bn")}>
              <option value="en">English</option>
              <option value="bn">বাংলা (Bangla)</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Theme</label>
            <Select value={theme} onChange={(e) => setTheme(e.target.value as "light" | "dark")}>
              <option value="dark">Dark Neutral (Emerald Accent)</option>
              <option value="light">Light Clean (Emerald Accent)</option>
            </Select>
          </div>
        </Card>

        <Card className="space-y-4">
          <h3 className="text-sm font-semibold text-fg">Default Translation Behavior</h3>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Default Mode</label>
            <Select value={defaultMode} onChange={(e) => setDefaultMode(e.target.value)}>
              {Object.entries(MODE_LABELS).map(([k, label]) => (
                <option key={k} value={k}>{label}</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Default Speaking Style</label>
            <Select value={style} onChange={(e) => setStyle(e.target.value)}>
              {Object.entries(TONE_LABELS).map(([k, label]) => (
                <option key={k} value={k}>{label}</option>
              ))}
            </Select>
          </div>
        </Card>
      </div>

      <Card className="space-y-4">
        <h3 className="text-sm font-semibold text-fg">Speech Detection & Assistant Controls</h3>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Speech Detection Mode</label>
            <Select value={vadMode} onChange={(e) => setVadMode(e.target.value as "auto" | "push_to_talk")}>
              <option value="auto">Automatic Speech Detection (VAD)</option>
              <option value="push_to_talk">Push-to-Talk Mode</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-muted">Push-to-Talk Key</label>
            <Input value={pttKey} onChange={(e) => setPttKey(e.target.value)} />
          </div>
        </div>
        <Switch
          checked={improveGrammar}
          onCheckedChange={setImproveGrammar}
          label="Improve English grammar automatically"
          description="Polishes phrasing naturally without changing meaning or figures."
        />
        <Switch
          checked={mixLang}
          onCheckedChange={setMixLang}
          label="Bengali-English mixed speech (Banglish) support"
          description="Handles code-switching with technical terminology seamlessly."
        />
        <Switch
          checked={autoDelivery}
          onCheckedChange={setAutoDelivery}
          label="Automatic outgoing speech delivery"
          description="Turn off to review translations before they are spoken to the client."
        />
      </Card>
    </div>
  );
}
