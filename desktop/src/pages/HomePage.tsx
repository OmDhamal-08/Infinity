import {
  AppWindow,
  CheckCircle2,
  Circle,
  CornerDownLeft,
  Cpu,
  Mic,
  Repeat,
  Terminal,
  Volume2,
} from "lucide-react";
import { type FormEvent, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { PendingConfirmationsBanner } from "@/components/ui/PendingConfirmationsBanner";
import { useAppStore } from "@/stores/appStore";

const QUICK_COMMANDS = ["What time is it?", "What's today's date?", "Open Notepad", "Help"];

export function HomePage() {
  const {
    status,
    voice,
    apps,
    tasks,
    taskSummary,
    aiStatus,
    monitoringStatus,
    activitySummary,
    activity,
    commandBusy,
    sendCommand,
    completeTask,
    setActiveSection,
  } = useAppStore();
  const [commandText, setCommandText] = useState("");
  const [speakReply, setSpeakReply] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!commandText.trim()) return;
    const cmd = commandText;
    setCommandText("");
    await sendCommand(cmd, speakReply);
  };

  const modelsMap = status?.models ?? {};
  const modelEntries = Object.entries(modelsMap);
  const readyCount = modelEntries.filter(([, ok]) => ok).length;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          Workspace
        </h1>
        <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
          Run local commands, launch registered Windows apps, and monitor your voice pipeline.
        </p>
      </div>

      <PendingConfirmationsBanner />

      {/* Quick command bar */}
      <Card>
        <CardContent className="space-y-3">
          <form onSubmit={(e) => void handleSubmit(e)} className="flex items-center gap-2">
            <div className="relative flex-1">
              <Terminal className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={commandText}
                onChange={(e) => setCommandText(e.target.value)}
                placeholder='Type a command (e.g. "open notepad", "what time is it")...'
                className="h-10 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] pl-9 pr-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
              />
            </div>

            <button
              type="button"
              onClick={() => setSpeakReply((v) => !v)}
              title="Speak response aloud via TTS"
              className={`inline-flex h-10 items-center gap-1.5 rounded-md border px-3 text-xs font-medium cursor-pointer ${
                speakReply
                  ? "border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--accent)]"
                  : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]"
              }`}
            >
              <Volume2 className="h-3.5 w-3.5" />
              Speak
            </button>

            <Button type="submit" variant="primary" size="lg" disabled={commandBusy}>
              <CornerDownLeft className="h-4 w-4" />
              Run
            </Button>
          </form>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-[var(--text-muted)] mr-1">Try:</span>
            {QUICK_COMMANDS.map((cmd) => (
              <button
                key={cmd}
                type="button"
                onClick={() => void sendCommand(cmd, speakReply)}
                className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1 text-xs text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                {cmd}
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Runtime snapshot row */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card>
          <CardContent className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span>Speech Recognition</span>
              <Cpu className="h-3.5 w-3.5 text-[var(--text-muted)]" />
            </div>
            <div className="text-sm font-semibold text-[var(--text-primary)]">
              {voice?.stt_model ?? "—"}
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              Device: {voice?.stt_device ?? "—"} ({voice?.stt_compute_type ?? "—"})
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span>Wake & Synthesis</span>
              <Mic className="h-3.5 w-3.5 text-[var(--text-muted)]" />
            </div>
            <div className="text-sm font-semibold text-[var(--text-primary)]">
              {voice?.wake_word_engine === "stt" ? "Hey Infinity (STT gate)" : "openWakeWord ONNX"}
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              TTS engine: {voice?.tts_engine ?? "—"}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
              <span>Local Voice Models</span>
              <Badge tone={readyCount === modelEntries.length && modelEntries.length > 0 ? "ok" : "warn"}>
                {readyCount}/{modelEntries.length} ready
              </Badge>
            </div>
            <div className="text-sm font-semibold text-[var(--text-primary)]">
              {apps.length} Registered Apps
            </div>
            <div className="text-xs text-[var(--text-muted)]">
              {aiStatus?.available
                ? `Local router + Gemini (${aiStatus.model})`
                : "Local deterministic router active"}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Activity & Quick Launch Apps */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Recent Session Activity</CardTitle>
            <span className="text-xs text-[var(--text-muted)]">{activity.length} entries</span>
          </CardHeader>
          <CardContent className="p-0">
            {activity.length === 0 ? (
              <div className="px-4 py-8 text-center text-sm text-[var(--text-muted)]">
                No commands run in this session yet. Type a command above or start voice listening.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)]">
                {activity.slice(0, 12).map((item) => (
                  <li key={item.id} className="px-4 py-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-[var(--text-primary)]">
                        {item.input_text ?? "Voice command"}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <Badge tone={item.success ? "ok" : "warn"}>{item.intent}</Badge>
                        <span className="text-[11px] text-[var(--text-muted)]">
                          {new Date(item.timestamp).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </div>
                    </div>
                    <p className="mt-1 text-xs text-[var(--text-secondary)]">
                      {item.response_text}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Quick-Launch Apps</CardTitle>
            <AppWindow className="h-4 w-4 text-[var(--text-muted)]" />
          </CardHeader>
          <CardContent className="p-3">
            {apps.length === 0 ? (
              <p className="py-6 text-center text-xs text-[var(--text-muted)]">
                No applications registered in apps.toml.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-1.5">
                {apps.slice(0, 8).map((app) => (
                  <button
                    key={app.name}
                    type="button"
                    disabled={commandBusy || !app.automation_allowed}
                    onClick={() => void sendCommand(`open ${app.name}`, false)}
                    className="flex items-center justify-between rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2 text-left text-xs hover:border-[var(--border-strong)] cursor-pointer disabled:opacity-50"
                  >
                    <span className="font-medium text-[var(--text-primary)]">{app.name}</span>
                    <span className="text-[11px] text-[var(--text-muted)]">{app.launch_type}</span>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Tasks Snapshot */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <CardTitle>Tasks Overview</CardTitle>
            <Badge tone="neutral">{taskSummary?.pending ?? 0} pending</Badge>
            <Badge tone="ok">{taskSummary?.completion_pct ?? 0}% complete</Badge>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setActiveSection("tasks")}>
            Open Tasks
          </Button>
        </CardHeader>
        <CardContent className="p-0">
          {tasks.filter((t) => t.status !== "done").length === 0 ? (
            <div className="px-4 py-5 text-center text-xs text-[var(--text-muted)]">
              No pending tasks. Say &ldquo;add task ...&rdquo; or open the Tasks tab to create one.
            </div>
          ) : (
            <ul className="divide-y divide-[var(--border-subtle)]">
              {tasks
                .filter((t) => t.status !== "done")
                .slice(0, 4)
                .map((task) => (
                  <li key={task.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-xs">
                    <div className="flex items-center gap-2.5">
                      <button
                        type="button"
                        onClick={() => void completeTask(task.id)}
                        aria-label={`Complete ${task.title}`}
                        className="text-[var(--text-muted)] hover:text-[var(--accent)] cursor-pointer"
                      >
                        {task.status === "done" ? (
                          <CheckCircle2 className="h-4 w-4 text-[var(--status-ok)]" />
                        ) : (
                          <Circle className="h-4 w-4" />
                        )}
                      </button>
                      <span className="font-medium text-[var(--text-primary)]">{task.title}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {task.recurrence === "daily" && (
                        <Badge tone="accent">
                          <Repeat className="h-3 w-3" />
                          Daily
                        </Badge>
                      )}
                      <Badge tone={task.priority === "urgent" ? "error" : "neutral"}>
                        {task.priority}
                      </Badge>
                      <Badge tone="neutral">{task.category}</Badge>
                    </div>
                  </li>
                ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Activity Snapshot */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <CardTitle>Activity Today</CardTitle>
            <Badge
              tone={
                !monitoringStatus?.consent_granted
                  ? "neutral"
                  : monitoringStatus.paused
                    ? "warn"
                    : "ok"
              }
            >
              {!monitoringStatus?.consent_granted
                ? "Consent required"
                : monitoringStatus.paused
                  ? "Paused"
                  : monitoringStatus.is_idle
                    ? "Idle"
                    : "Active"}
            </Badge>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setActiveSection("activity")}>
            Open Activity
          </Button>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
          <div className="text-[var(--text-secondary)]">
            {monitoringStatus?.current_app
              ? `Current: ${monitoringStatus.current_app}`
              : "No active foreground session"}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="ok">
              Productive: {Math.round((activitySummary?.productive_seconds ?? 0) / 60)}m
            </Badge>
            <Badge tone="accent">
              Learning: {Math.round((activitySummary?.learning_seconds ?? 0) / 60)}m
            </Badge>
            <Badge tone="neutral">
              Total: {Math.round((activitySummary?.total_active_seconds ?? 0) / 60)}m
            </Badge>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
