import {
  Activity,
  BarChart3,
  CheckSquare,
  Home,
  Mic,
  Moon,
  Settings,
  Timer,
  Workflow,
  X,
} from "lucide-react";
import type { ReactNode } from "react";
import { StatusBar } from "@/components/layout/StatusBar";
import { cn } from "@/lib/utils";
import { type NavSection, useAppStore } from "@/stores/appStore";

interface NavItem {
  id: NavSection;
  label: string;
  icon: typeof Home;
  phase?: string;
}

const ACTIVE_NAV: NavItem[] = [
  { id: "home", label: "Home", icon: Home },
  { id: "voice", label: "Voice Assistant", icon: Mic },
  { id: "settings", label: "Settings", icon: Settings },
];

const UPCOMING_NAV: NavItem[] = [
  { id: "automation", label: "Automation", icon: Workflow, phase: "P3" },
  { id: "tasks", label: "Tasks", icon: CheckSquare, phase: "P4" },
  { id: "activity", label: "Activity", icon: Activity, phase: "P6" },
  { id: "focus", label: "Focus Manager", icon: Timer, phase: "P7" },
  { id: "analytics", label: "Analytics", icon: BarChart3, phase: "P7" },
  { id: "wellness", label: "Sleep & Wellness", icon: Moon, phase: "P8" },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { activeSection, setActiveSection, notice, clearNotice, status } = useAppStore();

  return (
    <div className="flex h-full w-full overflow-hidden bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <aside className="flex w-56 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)]">
        <div className="flex h-12 items-center gap-2.5 border-b border-[var(--border-subtle)] px-4">
          <div className="flex h-6 w-6 items-center justify-center rounded-md bg-[var(--accent)] text-xs font-semibold text-white">
            ∞
          </div>
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold leading-tight">Infinity</div>
            <div className="text-[11px] text-[var(--text-muted)]">
              {status ? `v${status.version}` : "Desktop"}
            </div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3">
          <div className="space-y-0.5">
            {ACTIVE_NAV.map((item) => {
              const Icon = item.icon;
              const selected = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveSection(item.id)}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm transition-colors cursor-pointer",
                    selected
                      ? "bg-[var(--accent)] text-[var(--accent-foreground)] font-medium"
                      : "text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]",
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>

          <div className="mt-5 border-t border-[var(--border-subtle)] pt-3">
            <div className="px-2.5 pb-1.5 text-[11px] font-medium text-[var(--text-muted)]">
              Planned modules
            </div>
            <div className="space-y-0.5">
              {UPCOMING_NAV.map((item) => {
                const Icon = item.icon;
                const selected = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActiveSection(item.id)}
                    className={cn(
                      "flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer",
                      selected
                        ? "bg-[var(--bg-elevated)] text-[var(--text-primary)] font-medium"
                        : "text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-secondary)]",
                    )}
                  >
                    <span className="flex items-center gap-2.5 truncate">
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </span>
                    {item.phase && (
                      <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px]">
                        {item.phase}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        </nav>

        <div className="border-t border-[var(--border-subtle)] px-4 py-2.5 text-[11px] text-[var(--text-muted)]">
          Local-first mode · Offline ready
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <StatusBar />

        {notice && (
          <div
            role="status"
            className={cn(
              "flex items-center justify-between gap-3 border-b px-5 py-2 text-xs",
              notice.kind === "error"
                ? "border-[var(--status-error)]/30 bg-[var(--status-error)]/10 text-[var(--status-error)]"
                : notice.kind === "success"
                  ? "border-[var(--status-ok)]/30 bg-[var(--status-ok)]/10 text-[var(--status-ok)]"
                  : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]",
            )}
          >
            <span>{notice.text}</span>
            <button
              type="button"
              onClick={clearNotice}
              aria-label="Dismiss message"
              className="rounded p-0.5 hover:bg-black/10 cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        <main className="flex-1 overflow-y-auto px-6 py-5">{children}</main>
      </div>
    </div>
  );
}
