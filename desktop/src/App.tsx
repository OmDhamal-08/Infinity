import { RefreshCw } from "lucide-react";
import { useEffect } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { HomePage } from "@/pages/HomePage";
import { NudgePage } from "@/pages/NudgePage";
import { PlaceholderPage } from "@/pages/PlaceholderPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { VoicePage } from "@/pages/VoicePage";
import { useAppStore } from "@/stores/appStore";

const UPCOMING_META = {
  automation: {
    title: "Automation & Workflows",
    phase: "Phase 3",
    description:
      "Visual app registry editor, Chrome profile shortcuts, Gmail accounts, and verified multi-step workflows.",
    deliverables: [
      "GUI management for apps.toml and Windows app discovery",
      "Chrome --profile-directory and Gmail account index shortcuts",
      "Declarative multi-step workspace workflows with step verification",
    ],
  },
  tasks: {
    title: "Task Management",
    phase: "Phase 4",
    description:
      "Offline-first SQLite task manager with priorities, deadlines, completion progress, and optional Supabase sync.",
    deliverables: [
      "SQLite + SQLAlchemy 2 + Alembic local persistence",
      "Task CRUD, priorities, deadlines, and daily completion metrics",
      "Optional authenticated Supabase outbox sync and data export/delete",
    ],
  },
  activity: {
    title: "Activity Monitor",
    phase: "Phase 6",
    description:
      "Transparent, consent-first tracking of foreground applications, active website domains, and manual offline activities.",
    deliverables: [
      "Event-driven Windows foreground tracking (SetWinEventHook) and idle detection",
      "Optional Chrome MV3 extension communicating via Native Messaging",
      "Manual offline activity logging with instant pause controls",
    ],
  },
  focus: {
    title: "Balanced Focus Manager",
    phase: "Phase 7",
    description:
      "Context-aware distraction nudges evaluated against pending tasks, remaining daily time, planned breaks, and cooldowns.",
    deliverables: [
      "Deterministic Balanced distraction rules without punitive blocking",
      "Timed focus sessions with pause/resume and session summaries",
      "Interactive nudge actions (Start Focus, Remind in 15 min, Intentional)",
    ],
  },
  analytics: {
    title: "Productivity Analytics",
    phase: "Phase 7",
    description: "Daily and weekly summaries combining tasks, focus blocks, and activity categories.",
    deliverables: [
      "Local daily and weekly productivity charts (Recharts)",
      "Category breakdown across productive, learning, and break time",
    ],
  },
  wellness: {
    title: "Sleep & Wellness",
    phase: "Phase 8",
    description:
      "Bedtime/wake-up schedules, manually reported sleep logging, late-night laptop reminders, and screen-break prompts.",
    deliverables: [
      "Configurable bedtime/wake-up schedules via APScheduler",
      "Manually logged sleep consistency tracking and screen-break nudges",
    ],
  },
} as const;

export function App() {
  const isNudgeWindow =
    typeof window !== "undefined" &&
    new URLSearchParams(window.location.search).get("window") === "nudge";

  const { activeSection, connectionStatus, connectionError, initialize } = useAppStore();

  useEffect(() => {
    if (!isNudgeWindow) {
      void initialize();
    }
  }, [initialize, isNudgeWindow]);

  if (isNudgeWindow) {
    return <NudgePage />;
  }

  if (connectionStatus === "error") {
    return (
      <div className="flex h-full items-center justify-center bg-[var(--bg-canvas)] p-6">
        <div className="max-w-md space-y-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6">
          <h1 className="text-base font-semibold text-[var(--text-primary)]">
            Unable to connect to Infinity backend
          </h1>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            {connectionError ?? "The local Python sidecar did not respond."}
          </p>
          <Button variant="primary" onClick={() => void initialize()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Retry connection
          </Button>
        </div>
      </div>
    );
  }

  let content = <HomePage />;
  if (activeSection === "voice") {
    content = <VoicePage />;
  } else if (activeSection === "settings") {
    content = <SettingsPage />;
  } else if (activeSection !== "home") {
    const meta = UPCOMING_META[activeSection];
    content = (
      <PlaceholderPage
        title={meta.title}
        phase={meta.phase}
        description={meta.description}
        deliverables={[...meta.deliverables]}
      />
    );
  }

  return <AppShell>{content}</AppShell>;
}
