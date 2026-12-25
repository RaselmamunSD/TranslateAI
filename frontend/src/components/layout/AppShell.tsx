import { NavLink } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Activity,
  BookOpen,
  Briefcase,
  Compass,
  GraduationCap,
  Headphones,
  HelpCircle,
  History,
  KeyRound,
  LayoutDashboard,
  Maximize2,
  Mic,
  MicOff,
  Minimize2,
  Moon,
  Pause,
  Play,
  Radio,
  Settings,
  Shield,
  Square,
  Sun,
  UserCheck,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { Badge, Button } from "@/components/ui/primitives";
import { translations } from "@/i18n";
import { api } from "@/lib/api";
import { cn, formatDuration } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function AppShell({ children }: { children: React.ReactNode }) {
  const {
    wsConnected,
    session,
    theme,
    setTheme,
    language,
    setLanguage,
    compactMode,
    setCompactMode,
    toasts,
    dismissToast,
    setSession,
    notify,
  } = useAppStore();
  const t = translations[language];

  const navItems = [
    { to: "/", label: t.nav.dashboard, icon: LayoutDashboard },
    { to: "/live", label: t.nav.live, icon: Radio },
    { to: "/interview", label: t.nav.interview, icon: Briefcase },
    { to: "/interview-profile", label: t.nav.interviewProfile, icon: UserCheck },
    { to: "/mock-interview", label: t.nav.mockInterview, icon: GraduationCap },
    { to: "/audio", label: t.nav.audio, icon: Headphones },
    { to: "/history", label: t.nav.history, icon: History },
    { to: "/glossary", label: t.nav.glossary, icon: BookOpen },
    { to: "/voice", label: t.nav.voice, icon: Volume2 },
    { to: "/guides", label: t.nav.guides, icon: Compass },
    { to: "/api-usage", label: t.nav.api, icon: KeyRound },
    { to: "/privacy", label: t.nav.privacy, icon: Shield },
    { to: "/settings", label: t.nav.settings, icon: Settings },
    { to: "/help", label: t.nav.help, icon: HelpCircle },
  ];

  const handleTogglePause = async () => {
    try {
      const next = session.paused ? await api.resumeMeeting() : await api.pauseMeeting();
      setSession(next);
    } catch (e) {
      notify("error", String(e));
    }
  };

  const handleStop = async () => {
    try {
      const next = await api.stopMeeting();
      setSession(next);
      notify("info", "Meeting translation stopped.");
    } catch (e) {
      notify("error", String(e));
    }
  };

  const handleToggleOutMute = async () => {
    const next = await api.updateControls({ mute_outgoing_tts: !session.mute_outgoing_tts });
    setSession(next);
  };

  const handleToggleInMute = async () => {
    const next = await api.updateControls({ mute_incoming_tts: !session.mute_incoming_tts });
    setSession(next);
  };

  return (
    <div className="flex min-h-screen bg-bg text-fg">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-surface lg:flex">
        <div className="flex items-center gap-3 border-b border-border px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-sm shadow-emerald-500/30">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-fg">{t.brand}</div>
            <div className="text-[11px] text-muted">{t.tagline}</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-emerald-500/12 text-emerald-500"
                    : "text-muted hover:bg-surface-elevated hover:text-fg",
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-border p-4 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-muted">Backend WS</span>
            <Badge tone={wsConnected ? "emerald" : "rose"}>
              <span className={cn("h-1.5 w-1.5 rounded-full", wsConnected ? "bg-emerald-500" : "bg-rose-500")} />
              {wsConnected ? t.status.connected : t.status.disconnected}
            </Badge>
          </div>
          <div className="text-[11px] text-muted leading-snug">
            Local audio routing only. Not an official Upwork/Fiverr plugin.
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-border bg-surface/90 px-4 backdrop-blur lg:px-6">
          <div className="flex items-center gap-3">
            <Badge tone={session.active ? (session.paused ? "amber" : "emerald") : "neutral"}>
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  session.active ? (session.paused ? "bg-amber-500" : "bg-emerald-500 animate-pulse") : "bg-muted",
                )}
              />
              {session.active ? (session.paused ? t.status.paused : t.status.live) : t.status.idle}
            </Badge>
            {session.active && (
              <span className="font-mono text-xs text-muted">
                {formatDuration(session.duration_seconds)} • {session.latency_ms.toFixed(0)} ms
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setCompactMode(!compactMode)}
              title="Toggle Floating Compact Meeting Control"
            >
              {compactMode ? <Maximize2 className="h-4 w-4" /> : <Minimize2 className="h-4 w-4" />}
              <span className="hidden sm:inline">{t.actions.compact}</span>
            </Button>

            <Button
              variant="outline"
              size="sm"
              onClick={() => setLanguage(language === "en" ? "bn" : "en")}
            >
              {language === "en" ? "বাংলা" : "EN"}
            </Button>

            <Button
              variant="ghost"
              size="icon"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        {/* Scrollable route body */}
        <main className="flex-1 overflow-y-auto px-4 py-6 lg:px-8">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>

      {/* Floating Compact Meeting Control */}
      <AnimatePresence>
        {compactMode && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.96 }}
            className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-2xl border border-emerald-500/35 bg-surface/95 px-3.5 py-2.5 shadow-xl backdrop-blur"
          >
            <div className="pr-2 border-r border-border">
              <div className="text-[11px] font-semibold text-fg">
                {session.active ? (session.paused ? "Paused" : "Translating Live") : "Standby"}
              </div>
              <div className="font-mono text-[10px] text-muted">
                {formatDuration(session.duration_seconds)}
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={handleToggleOutMute} title="Mute Outgoing English Voice">
              {session.mute_outgoing_tts ? <MicOff className="h-4 w-4 text-rose-500" /> : <Mic className="h-4 w-4 text-emerald-500" />}
            </Button>
            <Button variant="ghost" size="icon" onClick={handleToggleInMute} title="Mute Incoming Bengali Voice">
              {session.mute_incoming_tts ? <VolumeX className="h-4 w-4 text-rose-500" /> : <Volume2 className="h-4 w-4 text-sky-500" />}
            </Button>
            {session.active && (
              <>
                <Button variant="secondary" size="icon" onClick={handleTogglePause}>
                  {session.paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                </Button>
                <Button variant="danger" size="icon" onClick={handleStop}>
                  <Square className="h-4 w-4" />
                </Button>
              </>
            )}
            <Button variant="ghost" size="icon" onClick={() => setCompactMode(false)}>
              <X className="h-4 w-4" />
            </Button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Toasts */}
      <div className="fixed top-16 right-4 z-50 flex flex-col gap-2 max-w-sm">
        <AnimatePresence>
          {toasts.map((toast) => (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 24 }}
              className={cn(
                "flex items-center justify-between gap-3 rounded-xl border px-4 py-2.5 text-xs font-medium shadow-lg backdrop-blur",
                toast.kind === "success" && "border-emerald-500/35 bg-surface text-emerald-500",
                toast.kind === "error" && "border-rose-500/35 bg-surface text-rose-500",
                toast.kind === "warning" && "border-amber-500/35 bg-surface text-amber-500",
                toast.kind === "info" && "border-border bg-surface text-fg",
              )}
            >
              <span>{toast.message}</span>
              <button onClick={() => dismissToast(toast.id)} className="opacity-70 hover:opacity-100">
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
