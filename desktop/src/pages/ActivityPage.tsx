import {
  Activity,
  Chrome,
  Clock,
  Pause,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { useAppStore } from "@/stores/appStore";
import type { ActivityCategory, ActivityKind, ActivitySessionRecord } from "@/types/api";

const CATEGORIES: ActivityCategory[] = [
  "productive",
  "learning",
  "entertainment",
  "neutral",
  "break",
  "unknown",
];

function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.round(totalSeconds));
  if (s < 60) return `${s}s`;
  const mins = Math.floor(s / 60);
  if (mins < 60) return `${mins}m`;
  const hours = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem > 0 ? `${hours}h ${rem}m` : `${hours}h`;
}

function categoryTone(category: ActivityCategory): "ok" | "accent" | "warn" | "error" | "neutral" {
  switch (category) {
    case "productive":
      return "ok";
    case "learning":
      return "accent";
    case "entertainment":
      return "warn";
    case "break":
      return "neutral";
    default:
      return "neutral";
  }
}

export function ActivityPage() {
  const {
    monitoringStatus,
    activitySummary,
    activitySessions,
    extensionRegistration,
    selectedActivityDate,
    monitoringLoading,
    settings,
    refreshMonitoring,
    grantMonitoringConsent,
    pauseMonitoring,
    resumeMonitoring,
    logManualActivity,
    deleteActivitySession,
    saveActivityRule,
    registerBrowserExtension,
  } = useAppStore();

  const [kindFilter, setKindFilter] = useState<"all" | ActivityKind>("all");
  const [manualTitle, setManualTitle] = useState("");
  const [manualCategory, setManualCategory] = useState<ActivityCategory>("learning");
  const [manualMinutes, setManualMinutes] = useState("30");
  const [manualNotes, setManualNotes] = useState("");
  const [extId, setExtId] = useState(
    extensionRegistration?.extension_id || settings?.monitoring.browser_extension_id || "",
  );
  const [registerChrome, setRegisterChrome] = useState(true);
  const [registerEdge, setRegisterEdge] = useState(true);
  const [showExtensionSetup, setShowExtensionSetup] = useState(false);

  useEffect(() => {
    void refreshMonitoring({
      date: selectedActivityDate,
      kind: kindFilter === "all" ? undefined : kindFilter,
    });
  }, [kindFilter, refreshMonitoring, selectedActivityDate]);

  useEffect(() => {
    const id = extensionRegistration?.extension_id || settings?.monitoring.browser_extension_id;
    if (id && !extId) {
      setExtId(id);
    }
  }, [extensionRegistration, extId, settings]);

  const handleLogManual = async (event: FormEvent) => {
    event.preventDefault();
    const mins = Number(manualMinutes);
    if (!manualTitle.trim() || !Number.isFinite(mins) || mins < 1) return;
    await logManualActivity({
      title: manualTitle.trim(),
      category: manualCategory,
      duration_minutes: Math.round(mins),
      notes: manualNotes.trim(),
    });
    setManualTitle("");
    setManualNotes("");
  };

  const handleRegisterExtension = async (event: FormEvent) => {
    event.preventDefault();
    if (!extId.trim()) return;
    await registerBrowserExtension(extId.trim(), registerChrome, registerEdge);
  };

  const handleReclassify = async (session: ActivitySessionRecord, nextCategory: ActivityCategory) => {
    if (session.kind === "manual") return;
    await saveActivityRule({
      kind: session.kind === "website" ? "domain" : "app",
      pattern: session.identifier,
      category: nextCategory,
      reclassify_existing: true,
    });
  };

  const consentGranted = monitoringStatus?.consent_granted ?? false;
  const isPaused = monitoringStatus?.paused ?? false;
  const isIdle = monitoringStatus?.is_idle ?? false;

  const statusLabel = !consentGranted
    ? "Consent required"
    : isPaused
      ? monitoringStatus?.paused_until
        ? `Paused until ${new Date(monitoringStatus.paused_until).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          })}`
        : "Paused"
      : isIdle
        ? "Idle"
        : "Active";

  const statusTone = !consentGranted
    ? "neutral"
    : isPaused
      ? "warn"
      : isIdle
        ? "accent"
        : "ok";

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
              Activity Monitor
            </h1>
            <Badge tone={statusTone}>{statusLabel}</Badge>
          </div>
          <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
            Local-only foreground app, browser domain, and offline activity tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={selectedActivityDate}
            onChange={(e) =>
              void refreshMonitoring({
                date: e.target.value,
                kind: kindFilter === "all" ? undefined : kindFilter,
              })
            }
            aria-label="Activity date"
            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
          />
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              void refreshMonitoring({
                date: selectedActivityDate,
                kind: kindFilter === "all" ? undefined : kindFilter,
              })
            }
            disabled={monitoringLoading}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          {consentGranted &&
            (isPaused ? (
              <Button variant="primary" size="sm" onClick={() => void resumeMonitoring()}>
                <Play className="h-3.5 w-3.5" />
                Resume
              </Button>
            ) : (
              <>
                <Button variant="secondary" size="sm" onClick={() => void pauseMonitoring(30)}>
                  <Clock className="h-3.5 w-3.5" />
                  Pause 30m
                </Button>
                <Button variant="secondary" size="sm" onClick={() => void pauseMonitoring()}>
                  <Pause className="h-3.5 w-3.5" />
                  Pause
                </Button>
              </>
            ))}
        </div>
      </div>

      {/* Explicit Consent Gate */}
      {!consentGranted && (
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[var(--accent)]" />
              <CardTitle>Monitoring Consent & Privacy Scope</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
              Activity tracking is off until you enable it. When enabled, Infinity records only
              foreground application names, elapsed idle time via Windows{" "}
              <code className="font-mono">GetLastInputInfo</code>, and active site hostnames if you
              connect the optional browser extension.
            </p>
            <ul className="list-disc space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
              <li>Zero keystroke capture, zero screenshots, and zero incognito tab tracking.</li>
              <li>Detailed session history stays strictly in local SQLite on this machine.</li>
              <li>Pause or clear history at any time from here or the Windows system tray.</li>
            </ul>
            <Button variant="primary" size="sm" onClick={() => void grantMonitoringConsent()}>
              Enable Activity Monitoring
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Live Context Strip */}
      {consentGranted && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <Card>
            <CardContent className="space-y-1 py-3">
              <div className="text-xs text-[var(--text-muted)]">Current Application</div>
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-sm font-medium text-[var(--text-primary)]">
                  {monitoringStatus?.current_app ?? (isIdle ? "Away / Idle" : "Waiting...")}
                </span>
                {monitoringStatus?.current_app_category && (
                  <Badge tone={categoryTone(monitoringStatus.current_app_category)}>
                    {monitoringStatus.current_app_category}
                  </Badge>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-1 py-3">
              <div className="text-xs text-[var(--text-muted)]">Browser Extension</div>
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-sm font-medium text-[var(--text-primary)]">
                  {monitoringStatus?.current_domain ??
                    (monitoringStatus?.extension_connected ? "Connected" : "Not connected")}
                </span>
                <Badge tone={monitoringStatus?.extension_connected ? "ok" : "neutral"}>
                  {monitoringStatus?.extension_connected ? "Live" : "Offline"}
                </Badge>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-1 py-3">
              <div className="text-xs text-[var(--text-muted)]">Tracked Today</div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium text-[var(--text-primary)]">
                  {formatDuration(activitySummary?.total_active_seconds ?? 0)}
                </span>
                <span className="text-xs text-[var(--text-secondary)]">
                  {formatDuration(
                    (activitySummary?.productive_seconds ?? 0) +
                      (activitySummary?.learning_seconds ?? 0),
                  )}{" "}
                  focused
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Daily Category Breakdown */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[
          {
            label: "Productive",
            sec: activitySummary?.productive_seconds ?? 0,
            tone: "ok" as const,
          },
          {
            label: "Learning",
            sec: activitySummary?.learning_seconds ?? 0,
            tone: "accent" as const,
          },
          {
            label: "Entertainment",
            sec: activitySummary?.entertainment_seconds ?? 0,
            tone: "warn" as const,
          },
          {
            label: "Neutral",
            sec: activitySummary?.neutral_seconds ?? 0,
            tone: "neutral" as const,
          },
          {
            label: "Breaks",
            sec: activitySummary?.break_seconds ?? 0,
            tone: "neutral" as const,
          },
        ].map((item) => (
          <Card key={item.label}>
            <CardContent className="space-y-1 py-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--text-muted)]">{item.label}</span>
                <Badge tone={item.tone}>{formatDuration(item.sec)}</Badge>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Top Apps & Top Domains */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Top Applications</CardTitle>
            <Activity className="h-4 w-4 text-[var(--text-muted)]" />
          </CardHeader>
          <CardContent className="p-0">
            {!activitySummary?.top_apps.length ? (
              <div className="px-4 py-6 text-center text-xs text-[var(--text-muted)]">
                No application activity recorded for {selectedActivityDate}.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {activitySummary.top_apps.slice(0, 6).map((item) => (
                  <li
                    key={item.identifier}
                    className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {item.subject}
                      </span>
                      <Badge tone={categoryTone(item.category)}>{item.category}</Badge>
                    </div>
                    <span className="shrink-0 font-mono text-[var(--text-secondary)]">
                      {formatDuration(item.seconds)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <CardTitle>Top Website Domains</CardTitle>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setShowExtensionSetup((v) => !v)}
              >
                <Chrome className="h-3.5 w-3.5" />
                {showExtensionSetup ? "Hide Setup" : "Extension Setup"}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {!activitySummary?.top_domains.length ? (
              <div className="px-4 py-6 text-center text-xs text-[var(--text-muted)]">
                No website domains recorded for {selectedActivityDate}.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {activitySummary.top_domains.slice(0, 6).map((item) => (
                  <li
                    key={item.identifier}
                    className="flex items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {item.subject}
                      </span>
                      <Badge tone={categoryTone(item.category)}>{item.category}</Badge>
                    </div>
                    <span className="shrink-0 font-mono text-[var(--text-secondary)]">
                      {formatDuration(item.seconds)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Browser Extension Setup Drawer */}
      {showExtensionSetup && (
        <Card>
          <CardHeader>
            <CardTitle>Chrome & Edge Extension Native Messaging</CardTitle>
            <Badge tone={extensionRegistration?.registered ? "ok" : "neutral"}>
              {extensionRegistration?.registered ? "Registered" : "Not Registered"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-3">
            <ol className="list-decimal space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
              <li>
                Open <code className="font-mono">chrome://extensions</code> or{" "}
                <code className="font-mono">edge://extensions</code> and enable Developer mode.
              </li>
              <li>
                Click <strong>Load unpacked</strong> and select the repository&rsquo;s{" "}
                <code className="font-mono">browser-extension</code> folder.
              </li>
              <li>Paste the generated 32-character Extension ID below and click Register.</li>
            </ol>

            <form onSubmit={(e) => void handleRegisterExtension(e)} className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  value={extId}
                  onChange={(e) => setExtId(e.target.value)}
                  placeholder="32-character extension ID (e.g. abcdefghijklmnopabcdefghijklmnop)"
                  aria-label="Browser Extension ID"
                  className="h-9 min-w-[280px] flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 font-mono text-xs text-[var(--text-primary)]"
                />
                <Button type="submit" variant="primary" size="sm">
                  Register Native Host
                </Button>
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--text-secondary)]">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={registerChrome}
                    onChange={(e) => setRegisterChrome(e.target.checked)}
                  />
                  Google Chrome (HKCU)
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={registerEdge}
                    onChange={(e) => setRegisterEdge(e.target.checked)}
                  />
                  Microsoft Edge (HKCU)
                </label>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Manual Offline Activity Logging */}
      <Card>
        <CardHeader>
          <CardTitle>Log Offline Activity</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => void handleLogManual(e)}
            className="grid grid-cols-1 gap-2.5 sm:grid-cols-12"
          >
            <input
              type="text"
              value={manualTitle}
              onChange={(e) => setManualTitle(e.target.value)}
              placeholder="Activity (e.g. Reading System Design, Lunch break)"
              aria-label="Manual activity title"
              className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)] sm:col-span-5"
            />
            <select
              value={manualCategory}
              onChange={(e) => setManualCategory(e.target.value as ActivityCategory)}
              aria-label="Manual activity category"
              className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)] sm:col-span-2"
            >
              {CATEGORIES.filter((c) => c !== "unknown").map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              max={1440}
              value={manualMinutes}
              onChange={(e) => setManualMinutes(e.target.value)}
              aria-label="Duration in minutes"
              className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)] sm:col-span-2"
            />
            <input
              type="text"
              value={manualNotes}
              onChange={(e) => setManualNotes(e.target.value)}
              placeholder="Optional notes"
              aria-label="Manual activity notes"
              className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)] sm:col-span-2"
            />
            <Button type="submit" variant="primary" size="sm" className="h-9 sm:col-span-1">
              <Plus className="h-3.5 w-3.5" />
              Log
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Activity Sessions Timeline */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2 w-full">
            <CardTitle>Recorded Sessions ({activitySessions.length})</CardTitle>
            <div className="flex items-center gap-1">
              {(["all", "app", "website", "manual"] as const).map((kind) => (
                <button
                  key={kind}
                  type="button"
                  onClick={() => setKindFilter(kind)}
                  className={`rounded-md px-2.5 py-1 text-xs capitalize cursor-pointer ${
                    kindFilter === kind
                      ? "bg-[var(--accent)] text-[var(--accent-foreground)] font-medium"
                      : "bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {kind === "all" ? "All" : `${kind}s`}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {activitySessions.length === 0 ? (
            <div className="px-4 py-8 text-center text-xs text-[var(--text-muted)]">
              No activity sessions recorded for {selectedActivityDate}.
            </div>
          ) : (
            <ul className="divide-y divide-[var(--border-subtle)]">
              {activitySessions.slice(0, 100).map((session) => (
                <li
                  key={session.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-xs"
                >
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="flex items-center gap-2">
                      <Badge tone="neutral">{session.kind}</Badge>
                      <span className="truncate font-medium text-[var(--text-primary)]">
                        {session.subject}
                      </span>
                      {session.window_title && (
                        <span className="truncate text-[var(--text-muted)]">
                          · {session.window_title}
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      {new Date(session.started_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}{" "}
                      –{" "}
                      {new Date(session.ended_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                      {session.notes ? ` · ${session.notes}` : ""}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[var(--text-secondary)]">
                      {formatDuration(session.duration_seconds)}
                    </span>
                    {session.kind === "manual" ? (
                      <Badge tone={categoryTone(session.category)}>{session.category}</Badge>
                    ) : (
                      <select
                        value={session.category}
                        onChange={(e) =>
                          void handleReclassify(session, e.target.value as ActivityCategory)
                        }
                        aria-label={`Category for ${session.subject}`}
                        className="h-7 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-1.5 text-[11px] text-[var(--text-primary)]"
                      >
                        {CATEGORIES.map((cat) => (
                          <option key={cat} value={cat}>
                            {cat}
                          </option>
                        ))}
                      </select>
                    )}
                    <button
                      type="button"
                      onClick={() => void deleteActivitySession(session.id)}
                      aria-label={`Delete ${session.subject}`}
                      className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--status-error)] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
