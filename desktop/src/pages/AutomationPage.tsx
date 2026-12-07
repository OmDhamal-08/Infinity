import {
  CheckCircle2,
  ExternalLink,
  FolderOpen,
  Globe,
  Mail,
  Play,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { type FormEvent, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Switch";
import { useAppStore } from "@/stores/appStore";
import type { BrowserKind, BrowserProfile, WorkflowStep } from "@/types/api";

type AutomationTab = "workflows" | "apps" | "shortcuts";

function summarizeStep(step: WorkflowStep, profiles: BrowserProfile[]): string {
  const friendlyProfile = (browser: BrowserKind, dir?: string | null): string => {
    if (!dir) return "";
    const match = profiles.find((p) => p.browser === browser && p.directory === dir);
    return match ? ` (${match.display_name})` : ` (${dir})`;
  };

  switch (step.type) {
    case "open_app":
      return `App: ${step.app_name}`;
    case "open_browser_profile":
      return `${step.browser === "chrome" ? "Chrome" : "Edge"}${friendlyProfile(
        step.browser,
        step.profile_directory,
      )}${step.urls.length ? ` · ${step.urls.length} URL(s)` : ""}`;
    case "open_gmail":
      return `Gmail${friendlyProfile(step.browser, step.profile_directory)} · u/${
        step.account_index
      }`;
    case "open_folder":
      return `Folder: ${step.path}`;
    case "open_file":
      return `File: ${step.path}`;
    case "wait":
      return `Wait ${step.seconds}s`;
  }
}

function ProfileSelect({
  browser,
  profiles,
  value,
  onChange,
  className = "",
}: {
  browser: BrowserKind;
  profiles: BrowserProfile[];
  value: string;
  onChange: (nextDir: string) => void;
  className?: string;
}) {
  const matching = profiles.filter((p) => p.browser === browser);
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={`h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)] ${className}`}
      aria-label="Browser profile"
    >
      <option value="">Default profile</option>
      {matching.map((prof) => (
        <option key={`${prof.browser}-${prof.directory}`} value={prof.directory}>
          {prof.display_name}
          {prof.email ? ` (${prof.email})` : ""}
        </option>
      ))}
    </select>
  );
}

export function AutomationPage() {
  const {
    apps,
    discoveredApps,
    discoverBusy,
    browserProfiles,
    gmailShortcuts,
    websiteBookmarks,
    folderBookmarks,
    workflows,
    workflowRunningId,
    liveWorkflowSteps,
    lastWorkflowRun,
    sendCommand,
    saveApp,
    removeApp,
    scanInstalledApps,
    saveGmailShortcut,
    removeGmailShortcut,
    launchGmailShortcut,
    saveWebsiteBookmark,
    removeWebsiteBookmark,
    launchWebsiteBookmark,
    launchBrowserProfile,
    refreshBrowserProfiles,
    saveFolderBookmark,
    removeFolderBookmark,
    launchFolderBookmark,
    saveWorkflow,
    removeWorkflow,
    installPlacementTemplate,
    executeWorkflow,
  } = useAppStore();

  const [tab, setTab] = useState<AutomationTab>("workflows");

  // Workflow builder state
  const [wfName, setWfName] = useState("");
  const [wfAliases, setWfAliases] = useState("");
  const [wfDesc, setWfDesc] = useState("");
  const [wfStopOnError, setWfStopOnError] = useState(true);
  const [wfSteps, setWfSteps] = useState<WorkflowStep[]>([
    { type: "open_app", app_name: "VS Code" },
  ]);
  const [newStepType, setNewStepType] = useState<WorkflowStep["type"]>("open_app");
  const [newStepValue, setNewStepValue] = useState("");
  const [newStepProfile, setNewStepProfile] = useState("");
  const [newStepBrowser, setNewStepBrowser] = useState<BrowserKind>("chrome");
  const [newStepAccountIdx, setNewStepAccountIdx] = useState(0);

  // App form state
  const [appFilter, setAppFilter] = useState("");
  const [appName, setAppName] = useState("");
  const [appAliases, setAppAliases] = useState("");
  const [appLaunchType, setAppLaunchType] = useState<"exe" | "aumid" | "uri">("exe");
  const [appTarget, setAppTarget] = useState("");
  const [appCategory, setAppCategory] = useState<
    "productive" | "learning" | "entertainment" | "neutral" | "unknown"
  >("productive");

  // Gmail, Website & Folder shortcut form state
  const [gmailName, setGmailName] = useState("");
  const [gmailAliases, setGmailAliases] = useState("");
  const [gmailBrowser, setGmailBrowser] = useState<BrowserKind>("chrome");
  const [gmailProfile, setGmailProfile] = useState("");
  const [gmailIndex, setGmailIndex] = useState(0);

  const [siteName, setSiteName] = useState("");
  const [siteAliases, setSiteAliases] = useState("");
  const [siteUrl, setSiteUrl] = useState("");
  const [siteBrowser, setSiteBrowser] = useState<BrowserKind>("chrome");
  const [siteProfile, setSiteProfile] = useState("");

  const [folderName, setFolderName] = useState("");
  const [folderAliases, setFolderAliases] = useState("");
  const [folderPath, setFolderPath] = useState("");

  const profileLabel = (browser: BrowserKind, dir: string | null): string => {
    if (!dir) return "Default";
    const match = browserProfiles.find((p) => p.browser === browser && p.directory === dir);
    return match ? match.display_name : dir;
  };

  const handleAddStep = () => {
    const val = newStepValue.trim();
    if (newStepType === "open_app" && val) {
      setWfSteps((prev) => [...prev, { type: "open_app", app_name: val }]);
      setNewStepValue("");
    } else if (newStepType === "open_browser_profile") {
      const urls = val
        .split(",")
        .map((u) => u.trim())
        .filter(Boolean);
      setWfSteps((prev) => [
        ...prev,
        {
          type: "open_browser_profile",
          browser: newStepBrowser,
          profile_directory: newStepProfile.trim() || null,
          urls,
        },
      ]);
      setNewStepValue("");
    } else if (newStepType === "open_gmail") {
      setWfSteps((prev) => [
        ...prev,
        {
          type: "open_gmail",
          browser: newStepBrowser,
          profile_directory: newStepProfile.trim() || null,
          account_index: newStepAccountIdx,
        },
      ]);
    } else if ((newStepType === "open_folder" || newStepType === "open_file") && val) {
      setWfSteps((prev) => [...prev, { type: newStepType, path: val }]);
      setNewStepValue("");
    } else if (newStepType === "wait") {
      const seconds = Math.max(0.1, Math.min(15, Number(val) || 1));
      setWfSteps((prev) => [...prev, { type: "wait", seconds }]);
      setNewStepValue("");
    }
  };

  const handleSaveWorkflow = async (event: FormEvent) => {
    event.preventDefault();
    if (!wfName.trim() || wfSteps.length === 0) return;
    await saveWorkflow({
      name: wfName.trim(),
      aliases: wfAliases
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      description: wfDesc.trim(),
      stop_on_error: wfStopOnError,
      steps: wfSteps,
    });
    setWfName("");
    setWfAliases("");
    setWfDesc("");
    setWfSteps([{ type: "open_app", app_name: "VS Code" }]);
  };

  const handleSaveApp = async (event: FormEvent) => {
    event.preventDefault();
    if (!appName.trim() || !appTarget.trim()) return;
    await saveApp({
      name: appName.trim(),
      aliases: appAliases
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      category: appCategory,
      launch_type: appLaunchType,
      target: appTarget.trim(),
      automation_allowed: true,
      verify: appLaunchType === "exe" ? "process" : "none",
    });
    setAppName("");
    setAppAliases("");
    setAppTarget("");
  };

  const handleSaveGmail = async (event: FormEvent) => {
    event.preventDefault();
    if (!gmailName.trim()) return;
    await saveGmailShortcut({
      name: gmailName.trim(),
      aliases: gmailAliases
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      browser: gmailBrowser,
      profile_directory: gmailProfile.trim() || null,
      account_index: gmailIndex,
    });
    setGmailName("");
    setGmailAliases("");
  };

  const handleSaveWebsite = async (event: FormEvent) => {
    event.preventDefault();
    if (!siteName.trim() || !siteUrl.trim()) return;
    await saveWebsiteBookmark({
      name: siteName.trim(),
      aliases: siteAliases
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      url: siteUrl.trim(),
      browser: siteBrowser,
      profile_directory: siteProfile.trim() || null,
    });
    setSiteName("");
    setSiteAliases("");
    setSiteUrl("");
  };

  const handleSaveFolder = async (event: FormEvent) => {
    event.preventDefault();
    if (!folderName.trim() || !folderPath.trim()) return;
    await saveFolderBookmark({
      name: folderName.trim(),
      aliases: folderAliases
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      path: folderPath.trim(),
    });
    setFolderName("");
    setFolderAliases("");
    setFolderPath("");
  };

  const filteredApps = apps.filter((app) => {
    const q = appFilter.trim().toLowerCase();
    if (!q) return true;
    return (
      app.name.toLowerCase().includes(q) ||
      app.aliases.some((a) => a.toLowerCase().includes(q)) ||
      (app.target ?? "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          Automation & Workflows
        </h1>
        <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
          Manage your Windows app registry, live Chrome/Edge profiles, Gmail shortcuts, website &
          folder bookmarks, and verified multi-step workflows.
        </p>
      </div>

      {/* Tabs */}
      <div className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
        {(
          [
            ["workflows", `Workflows (${workflows.length})`],
            ["apps", `App Registry (${apps.length})`],
            ["shortcuts", "Profiles, Gmail, Websites & Folders"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              tab === id
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "workflows" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-3">
            <div>
              <div className="text-sm font-medium text-[var(--text-primary)]">
                Starter Workspace Template
              </div>
              <div className="text-xs text-[var(--text-secondary)]">
                Create a verified Placement Workspace (VS Code, Chrome coding portals, Gmail, and
                Documents folder).
              </div>
            </div>
            <Button
              variant="primary"
              size="sm"
              onClick={() =>
                void installPlacementTemplate({
                  profile_directory: browserProfiles[0]?.directory ?? "Default",
                  gmail_account_index: 0,
                  workspace_folder: "Documents",
                })
              }
            >
              <Sparkles className="h-3.5 w-3.5" />
              Create Placement Workspace
            </Button>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Saved Workflows</CardTitle>
              <span className="text-xs text-[var(--text-muted)]">
                Say &ldquo;run &lt;name&gt; workspace&rdquo; or click Run
              </span>
            </CardHeader>
            <CardContent className="p-0">
              {workflows.length === 0 ? (
                <div className="px-4 py-8 text-center text-xs text-[var(--text-muted)]">
                  No workflows saved yet. Create the Placement Workspace starter above or build a
                  custom workflow below.
                </div>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)]">
                  {workflows.map((wf) => {
                    const isRunning = workflowRunningId === wf.id;
                    return (
                      <div key={wf.id} className="space-y-2 px-4 py-3.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="text-sm font-semibold text-[var(--text-primary)]">
                                {wf.name}
                              </span>
                              <Badge tone="neutral">{wf.steps.length} steps</Badge>
                            </div>
                            {wf.description && (
                              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                                {wf.description}
                              </p>
                            )}
                          </div>
                          <div className="flex items-center gap-2">
                            <Button
                              size="sm"
                              variant="primary"
                              disabled={workflowRunningId !== null}
                              onClick={() => void executeWorkflow(wf.id)}
                            >
                              <Play className="h-3.5 w-3.5" />
                              {isRunning ? "Running..." : "Run"}
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => void removeWorkflow(wf.id)}
                              aria-label={`Delete ${wf.name}`}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </div>

                        <div className="flex flex-wrap gap-1.5">
                          {wf.steps.map((step, idx) => (
                            <span
                              key={`${wf.id}-step-${idx}`}
                              className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]"
                            >
                              {idx + 1}. {step.label || summarizeStep(step, browserProfiles)}
                            </span>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          {(liveWorkflowSteps.length > 0 || lastWorkflowRun) && (
            <Card>
              <CardHeader>
                <CardTitle>
                  Step Verification{lastWorkflowRun ? ` — ${lastWorkflowRun.workflow_name}` : ""}
                </CardTitle>
                {lastWorkflowRun && (
                  <Badge tone={lastWorkflowRun.success ? "ok" : "error"}>
                    {lastWorkflowRun.passed_steps}/{lastWorkflowRun.total_steps} verified
                  </Badge>
                )}
              </CardHeader>
              <CardContent className="divide-y divide-[var(--border-subtle)] p-0">
                {liveWorkflowSteps.map((step) => (
                  <div
                    key={step.index}
                    className="flex items-center justify-between gap-3 px-4 py-2.5 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      {step.status === "passed" ? (
                        <CheckCircle2 className="h-4 w-4 text-[var(--status-ok)]" />
                      ) : (
                        <XCircle className="h-4 w-4 text-[var(--status-error)]" />
                      )}
                      <div>
                        <div className="font-medium text-[var(--text-primary)]">{step.label}</div>
                        <div className="text-[var(--text-secondary)]">{step.message}</div>
                      </div>
                    </div>
                    <span className="font-mono text-[11px] text-[var(--text-muted)]">
                      {step.duration_ms} ms
                    </span>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Create Custom Workflow</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={(e) => void handleSaveWorkflow(e)} className="space-y-4">
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <input
                    type="text"
                    value={wfName}
                    onChange={(e) => setWfName(e.target.value)}
                    placeholder="Workflow name (e.g. Deep Study)"
                    className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                    required
                  />
                  <input
                    type="text"
                    value={wfAliases}
                    onChange={(e) => setWfAliases(e.target.value)}
                    placeholder="Voice aliases (comma-separated, e.g. study, focus setup)"
                    className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                  />
                </div>
                <input
                  type="text"
                  value={wfDesc}
                  onChange={(e) => setWfDesc(e.target.value)}
                  placeholder="Short description"
                  className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                />

                <div className="space-y-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3">
                  <div className="text-xs font-medium text-[var(--text-secondary)]">Add step</div>
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={newStepType}
                      onChange={(e) => setNewStepType(e.target.value as WorkflowStep["type"])}
                      className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 text-xs text-[var(--text-primary)]"
                    >
                      <option value="open_app">Open App</option>
                      <option value="open_browser_profile">Open Browser Profile</option>
                      <option value="open_gmail">Open Gmail Account</option>
                      <option value="open_folder">Open Folder</option>
                      <option value="open_file">Open File</option>
                      <option value="wait">Wait (seconds)</option>
                    </select>

                    {(newStepType === "open_browser_profile" || newStepType === "open_gmail") && (
                      <>
                        <select
                          value={newStepBrowser}
                          onChange={(e) => {
                            setNewStepBrowser(e.target.value as BrowserKind);
                            setNewStepProfile("");
                          }}
                          className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 text-xs text-[var(--text-primary)]"
                        >
                          <option value="chrome">Chrome</option>
                          <option value="edge">Edge</option>
                        </select>
                        <ProfileSelect
                          browser={newStepBrowser}
                          profiles={browserProfiles}
                          value={newStepProfile}
                          onChange={setNewStepProfile}
                          className="bg-[var(--bg-surface)]"
                        />
                      </>
                    )}

                    {newStepType === "open_gmail" ? (
                      <input
                        type="number"
                        min={0}
                        max={20}
                        value={newStepAccountIdx}
                        onChange={(e) => setNewStepAccountIdx(Number(e.target.value))}
                        className="h-8 w-20 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 text-xs text-[var(--text-primary)]"
                        title="Account slot (usually 0)"
                      />
                    ) : (
                      <input
                        type="text"
                        value={newStepValue}
                        onChange={(e) => setNewStepValue(e.target.value)}
                        placeholder={
                          newStepType === "open_app"
                            ? "App name (e.g. VS Code)"
                            : newStepType === "open_browser_profile"
                              ? "URLs comma-separated (e.g. leetcode.com)"
                              : newStepType === "wait"
                                ? "Seconds (e.g. 1.5)"
                                : "Folder bookmark name or path"
                        }
                        className="h-8 min-w-[200px] flex-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 text-xs text-[var(--text-primary)]"
                      />
                    )}

                    <Button type="button" size="sm" variant="secondary" onClick={handleAddStep}>
                      <Plus className="h-3.5 w-3.5" />
                      Add step
                    </Button>
                  </div>

                  {wfSteps.length > 0 && (
                    <ul className="space-y-1 pt-1">
                      {wfSteps.map((step, idx) => (
                        <li
                          key={idx}
                          className="flex items-center justify-between rounded bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs"
                        >
                          <span>
                            {idx + 1}. {summarizeStep(step, browserProfiles)}
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              setWfSteps((prev) => prev.filter((_, i) => i !== idx))
                            }
                            className="text-[var(--text-muted)] hover:text-[var(--status-error)] cursor-pointer"
                          >
                            Remove
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                    <Switch
                      checked={wfStopOnError}
                      onChange={setWfStopOnError}
                      label="Stop on first failed step"
                    />
                    <span>Stop remaining steps if one fails</span>
                  </div>
                  <Button type="submit" variant="primary" size="sm">
                    Save Workflow
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "apps" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="relative w-72">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={appFilter}
                onChange={(e) => setAppFilter(e.target.value)}
                placeholder="Filter registered apps..."
                className="h-9 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] pl-8 pr-3 text-xs text-[var(--text-primary)]"
              />
            </div>

            <Button
              size="sm"
              variant="secondary"
              disabled={discoverBusy}
              onClick={() => void scanInstalledApps()}
            >
              <Sparkles className="h-3.5 w-3.5" />
              {discoverBusy ? "Scanning Windows..." : "Scan Installed Windows Apps"}
            </Button>
          </div>

          {discoveredApps.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Discovered Windows Applications (FS-004)</CardTitle>
                <span className="text-xs text-[var(--text-muted)]">
                  {discoveredApps.filter((d) => !d.already_registered).length} new
                </span>
              </CardHeader>
              <CardContent className="max-h-64 divide-y divide-[var(--border-subtle)] overflow-y-auto p-0">
                {discoveredApps.slice(0, 40).map((item) => (
                  <div
                    key={`${item.source}-${item.name}`}
                    className="flex items-center justify-between gap-3 px-4 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="font-medium text-[var(--text-primary)]">{item.name}</div>
                      <div className="truncate font-mono text-[11px] text-[var(--text-muted)]">
                        {item.target}
                      </div>
                    </div>
                    {item.already_registered ? (
                      <Badge tone="ok">Registered</Badge>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          void saveApp({
                            name: item.name,
                            aliases: [item.name.toLowerCase()],
                            launch_type: item.launch_type,
                            target: item.target,
                            category: "unknown",
                            automation_allowed: true,
                            verify: item.launch_type === "exe" ? "process" : "none",
                          })
                        }
                      >
                        <Plus className="h-3 w-3" />
                        Add
                      </Button>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Registered Applications</CardTitle>
              <span className="text-xs text-[var(--text-muted)]">
                Stored in %APPDATA%\Infinity\apps.toml
              </span>
            </CardHeader>
            <CardContent className="divide-y divide-[var(--border-subtle)] p-0">
              {filteredApps.map((app) => (
                <div
                  key={app.name}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-xs"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-[var(--text-primary)]">{app.name}</span>
                      <Badge tone={app.source === "user" ? "accent" : "neutral"}>
                        {app.is_override ? "override" : app.source ?? "default"}
                      </Badge>
                      <span className="text-[11px] text-[var(--text-muted)]">
                        {app.launch_type}
                      </span>
                    </div>
                    <div className="mt-0.5 truncate font-mono text-[11px] text-[var(--text-muted)]">
                      {app.target || app.aliases.join(", ")}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Switch
                      checked={app.automation_allowed}
                      onChange={(allowed) =>
                        void saveApp({
                          name: app.name,
                          aliases: app.aliases,
                          category: app.category,
                          launch_type: app.launch_type,
                          target: app.target || app.name,
                          args: app.args ?? [],
                          automation_allowed: allowed,
                          verify: app.verify ?? "process",
                        })
                      }
                      label={`Allow automation for ${app.name}`}
                    />
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={!app.automation_allowed}
                      onClick={() => void sendCommand(`open ${app.name}`, false)}
                    >
                      Launch
                    </Button>
                    {app.source === "user" && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => void removeApp(app.name)}
                        aria-label={`Remove ${app.name}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Add Custom Application</CardTitle>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => void handleSaveApp(e)}
                className="grid grid-cols-1 gap-3 md:grid-cols-2"
              >
                <input
                  type="text"
                  value={appName}
                  onChange={(e) => setAppName(e.target.value)}
                  placeholder="Display name (e.g. Obsidian)"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                  required
                />
                <input
                  type="text"
                  value={appAliases}
                  onChange={(e) => setAppAliases(e.target.value)}
                  placeholder="Voice aliases (comma-separated)"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                />
                <select
                  value={appLaunchType}
                  onChange={(e) => setAppLaunchType(e.target.value as "exe" | "aumid" | "uri")}
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                >
                  <option value="exe">Executable (.exe path or PATH name)</option>
                  <option value="aumid">Windows Store AUMID</option>
                  <option value="uri">Windows URI Scheme (e.g. ms-settings:)</option>
                </select>
                <select
                  value={appCategory}
                  onChange={(e) =>
                    setAppCategory(
                      e.target.value as
                        | "productive"
                        | "learning"
                        | "entertainment"
                        | "neutral"
                        | "unknown",
                    )
                  }
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)]"
                >
                  <option value="productive">Productive</option>
                  <option value="learning">Learning</option>
                  <option value="neutral">Neutral</option>
                  <option value="entertainment">Entertainment</option>
                </select>
                <input
                  type="text"
                  value={appTarget}
                  onChange={(e) => setAppTarget(e.target.value)}
                  placeholder="Target path, AUMID, or URI"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)] md:col-span-2"
                  required
                />
                <div className="md:col-span-2 flex justify-end">
                  <Button type="submit" variant="primary" size="sm">
                    Save Application
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "shortcuts" && (
        <div className="space-y-4">
          {/* Live Chrome/Edge Profiles */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Live Chrome & Edge Profiles</CardTitle>
                <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                  Voice commands match your profile names live (e.g. &ldquo;open personal
                  email&rdquo; or &ldquo;open professional&rdquo;). Renaming a profile in Chrome
                  updates automatically.
                </p>
              </div>
              <Button size="sm" variant="ghost" onClick={() => void refreshBrowserProfiles()}>
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </Button>
            </CardHeader>
            <CardContent className="p-0">
              {browserProfiles.length === 0 ? (
                <div className="px-4 py-6 text-center text-xs text-[var(--text-muted)]">
                  No local Chrome or Edge profiles detected.
                </div>
              ) : (
                <div className="divide-y divide-[var(--border-subtle)]">
                  {browserProfiles.map((profile) => (
                    <div
                      key={`${profile.browser}-${profile.directory}`}
                      className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-[var(--text-primary)]">
                            {profile.display_name}
                          </span>
                          <Badge tone="neutral">
                            {profile.browser === "chrome" ? "Chrome" : "Edge"}
                          </Badge>
                        </div>
                        {profile.email && (
                          <div className="text-[11px] text-[var(--text-secondary)]">
                            {profile.email}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() =>
                            void launchBrowserProfile({
                              browser: profile.browser,
                              profile_directory: profile.directory,
                              open_gmail: false,
                            })
                          }
                        >
                          <Globe className="h-3.5 w-3.5" />
                          Open {profile.browser === "chrome" ? "Chrome" : "Edge"}
                        </Button>
                        <Button
                          size="sm"
                          variant="primary"
                          onClick={() =>
                            void launchBrowserProfile({
                              browser: profile.browser,
                              profile_directory: profile.directory,
                              open_gmail: true,
                              account_index: 0,
                            })
                          }
                        >
                          <Mail className="h-3.5 w-3.5" />
                          Open Gmail
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Website Bookmarks */}
            <Card>
              <CardHeader>
                <CardTitle>Website Bookmarks</CardTitle>
                <ExternalLink className="h-4 w-4 text-[var(--text-muted)]" />
              </CardHeader>
              <CardContent className="space-y-3">
                {websiteBookmarks.length > 0 && (
                  <div className="divide-y divide-[var(--border-subtle)] rounded-md border border-[var(--border-subtle)]">
                    {websiteBookmarks.map((site) => (
                      <div
                        key={site.id}
                        className="flex items-center justify-between gap-2 px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="font-medium text-[var(--text-primary)]">{site.name}</div>
                          <div className="truncate font-mono text-[11px] text-[var(--text-muted)]">
                            {site.url} · {profileLabel(site.browser, site.profile_directory)}
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void launchWebsiteBookmark(site.id)}
                          >
                            Open
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => void removeWebsiteBookmark(site.id)}
                            aria-label={`Delete ${site.name}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <form onSubmit={(e) => void handleSaveWebsite(e)} className="space-y-2">
                  <input
                    type="text"
                    value={siteName}
                    onChange={(e) => setSiteName(e.target.value)}
                    placeholder="Site name (e.g. LeetCode, GitHub)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    required
                  />
                  <input
                    type="text"
                    value={siteUrl}
                    onChange={(e) => setSiteUrl(e.target.value)}
                    placeholder="URL (e.g. https://leetcode.com)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    required
                  />
                  <input
                    type="text"
                    value={siteAliases}
                    onChange={(e) => setSiteAliases(e.target.value)}
                    placeholder="Voice aliases (optional, comma-separated)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  />
                  <div className="flex gap-2">
                    <select
                      value={siteBrowser}
                      onChange={(e) => {
                        setSiteBrowser(e.target.value as BrowserKind);
                        setSiteProfile("");
                      }}
                      className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                    >
                      <option value="chrome">Chrome</option>
                      <option value="edge">Edge</option>
                    </select>
                    <ProfileSelect
                      browser={siteBrowser}
                      profiles={browserProfiles}
                      value={siteProfile}
                      onChange={setSiteProfile}
                      className="flex-1"
                    />
                  </div>
                  <Button type="submit" size="sm" variant="primary">
                    Save Website Bookmark
                  </Button>
                </form>
              </CardContent>
            </Card>

            {/* Folder Bookmarks */}
            <Card>
              <CardHeader>
                <CardTitle>Folder Bookmarks</CardTitle>
                <FolderOpen className="h-4 w-4 text-[var(--text-muted)]" />
              </CardHeader>
              <CardContent className="space-y-3">
                {folderBookmarks.length > 0 && (
                  <div className="divide-y divide-[var(--border-subtle)] rounded-md border border-[var(--border-subtle)]">
                    {folderBookmarks.map((bm) => (
                      <div
                        key={bm.id}
                        className="flex items-center justify-between gap-2 px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="font-medium text-[var(--text-primary)]">{bm.name}</div>
                          <div className="truncate font-mono text-[11px] text-[var(--text-muted)]">
                            {bm.path}
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void launchFolderBookmark(bm.id)}
                          >
                            Open
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => void removeFolderBookmark(bm.id)}
                            aria-label={`Delete ${bm.name}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <form onSubmit={(e) => void handleSaveFolder(e)} className="space-y-2">
                  <input
                    type="text"
                    value={folderName}
                    onChange={(e) => setFolderName(e.target.value)}
                    placeholder="Bookmark name (e.g. Completed Projects)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    required
                  />
                  <input
                    type="text"
                    value={folderAliases}
                    onChange={(e) => setFolderAliases(e.target.value)}
                    placeholder="Voice aliases (optional, e.g. finished projects)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  />
                  <input
                    type="text"
                    value={folderPath}
                    onChange={(e) => setFolderPath(e.target.value)}
                    placeholder="Folder path (e.g. D:\Projects\Completed)"
                    className="h-8 w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                    required
                  />
                  <Button type="submit" size="sm" variant="primary">
                    Save Folder Bookmark
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Custom Gmail Shortcuts (optional aliases / multi-account slots) */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Custom Gmail Aliases & Multi-Account Slots</CardTitle>
                <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">
                  Optional: assign custom voice nicknames or pick a secondary Gmail slot (u/1, u/2)
                  inside a shared browser profile.
                </p>
              </div>
              <Mail className="h-4 w-4 text-[var(--text-muted)]" />
            </CardHeader>
            <CardContent className="space-y-3">
              {gmailShortcuts.length > 0 && (
                <div className="divide-y divide-[var(--border-subtle)] rounded-md border border-[var(--border-subtle)]">
                  {gmailShortcuts.map((shortcut) => (
                    <div
                      key={shortcut.id}
                      className="flex items-center justify-between gap-2 px-3 py-2 text-xs"
                    >
                      <div>
                        <div className="font-medium text-[var(--text-primary)]">
                          {shortcut.name}
                        </div>
                        <div className="text-[11px] text-[var(--text-muted)]">
                          {shortcut.browser === "chrome" ? "Chrome" : "Edge"} ·{" "}
                          {profileLabel(shortcut.browser, shortcut.profile_directory)} · slot u/
                          {shortcut.account_index}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void launchGmailShortcut(shortcut.id)}
                        >
                          Open
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => void removeGmailShortcut(shortcut.id)}
                          aria-label={`Delete ${shortcut.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <form
                onSubmit={(e) => void handleSaveGmail(e)}
                className="grid grid-cols-1 gap-2 md:grid-cols-5"
              >
                <input
                  type="text"
                  value={gmailName}
                  onChange={(e) => setGmailName(e.target.value)}
                  placeholder="Alias name (e.g. College Gmail)"
                  className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                  required
                />
                <input
                  type="text"
                  value={gmailAliases}
                  onChange={(e) => setGmailAliases(e.target.value)}
                  placeholder="Extra aliases"
                  className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                />
                <select
                  value={gmailBrowser}
                  onChange={(e) => {
                    setGmailBrowser(e.target.value as BrowserKind);
                    setGmailProfile("");
                  }}
                  className="h-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                >
                  <option value="chrome">Chrome</option>
                  <option value="edge">Edge</option>
                </select>
                <ProfileSelect
                  browser={gmailBrowser}
                  profiles={browserProfiles}
                  value={gmailProfile}
                  onChange={setGmailProfile}
                />
                <div className="flex gap-2">
                  <input
                    type="number"
                    min={0}
                    max={20}
                    value={gmailIndex}
                    onChange={(e) => setGmailIndex(Number(e.target.value))}
                    className="h-8 w-16 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                    title="Gmail account slot (usually 0)"
                  />
                  <Button type="submit" size="sm" variant="primary" className="flex-1">
                    Save
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
