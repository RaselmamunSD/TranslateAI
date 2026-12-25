import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/layout/AppShell";
import { OnboardingWizard } from "@/components/onboarding/OnboardingWizard";
import { api } from "@/lib/api";
import { useLiveWebSocket } from "@/lib/useLiveWebSocket";
import { ApiUsagePage } from "@/pages/ApiUsagePage";
import { AudioDevicesPage } from "@/pages/AudioDevicesPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { GeneralSettingsPage } from "@/pages/GeneralSettingsPage";
import { GlossaryPage } from "@/pages/GlossaryPage";
import { HelpTroubleshootingPage } from "@/pages/HelpTroubleshootingPage";
import { InterviewAssistantPage } from "@/pages/InterviewAssistantPage";
import { InterviewProfilePage } from "@/pages/InterviewProfilePage";
import { LiveTranslationPage } from "@/pages/LiveTranslationPage";
import { MeetingHistoryPage } from "@/pages/MeetingHistoryPage";
import { MockInterviewPage } from "@/pages/MockInterviewPage";
import { PlatformGuidesPage } from "@/pages/PlatformGuidesPage";
import { PrivacySecurityPage } from "@/pages/PrivacySecurityPage";
import { VoiceSettingsPage } from "@/pages/VoiceSettingsPage";
import { useAppStore } from "@/store/useAppStore";

function AppContent() {
  useLiveWebSocket();
  const { theme, showOnboarding, setShowOnboarding } = useAppStore();

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
    retry: 1,
  });

  useEffect(() => {
    if (settings && !settings.onboarding_completed) {
      setShowOnboarding(true);
    }
  }, [settings, setShowOnboarding]);

  return (
    <>
      <AppShell>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/live" element={<LiveTranslationPage />} />
          <Route path="/interview" element={<InterviewAssistantPage />} />
          <Route path="/interview-profile" element={<InterviewProfilePage />} />
          <Route path="/mock-interview" element={<MockInterviewPage />} />
          <Route path="/audio" element={<AudioDevicesPage />} />
          <Route path="/history" element={<MeetingHistoryPage />} />
          <Route path="/glossary" element={<GlossaryPage />} />
          <Route path="/voice" element={<VoiceSettingsPage />} />
          <Route path="/guides" element={<PlatformGuidesPage />} />
          <Route path="/api-usage" element={<ApiUsagePage />} />
          <Route path="/privacy" element={<PrivacySecurityPage />} />
          <Route path="/settings" element={<GeneralSettingsPage />} />
          <Route path="/help" element={<HelpTroubleshootingPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
      {showOnboarding && <OnboardingWizard onComplete={() => setShowOnboarding(false)} />}
    </>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

export default App;
