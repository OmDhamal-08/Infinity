import { create } from "zustand";
import { InfinityApiClient } from "@/lib/api";
import {
  getAutostartEnabled,
  getBackendConnection,
  listenToEvent,
  setAutostartEnabled,
  setMinimizeToTray,
} from "@/lib/tauri";
import { InfinityEventSocket } from "@/lib/ws";
import type {
  ActivityCategory,
  ActivityItem,
  ActivityKind,
  ActivityRuleRecord,
  ActivityRuleUpsertRequest,
  ActivitySessionRecord,
  AIModelInfo,
  AIStatus,
  AppInfo,
  AppUpsertRequest,
  AudioDeviceInfo,
  BrowserProfile,
  DailyActivitySummary,
  DiscoveredApp,
  FolderBookmark,
  FolderBookmarkUpsertRequest,
  GmailShortcut,
  GmailShortcutUpsertRequest,
  LiveTranscript,
  LocalDataExport,
  ManualActivityRequest,
  MicTestResponse,
  MonitoringStatus,
  NativeHostRegistration,
  OpenBrowserProfileRequest,
  PendingConfirmation,
  PlacementTemplateRequest,
  SettingsPatchRequest,
  SettingsResponse,
  StatusResponse,
  SyncStatus,
  TaskCategory,
  TaskCreateRequest,
  TaskItem,
  TaskPriority,
  TaskStatus,
  TaskSummary,
  TaskUpdateRequest,
  VoiceLifecycleStatus,
  VoiceStateResponse,
  WebsiteBookmark,
  WebsiteBookmarkUpsertRequest,
  WorkflowDefinition,
  WorkflowRunResult,
  WorkflowStepResult,
  WorkflowUpsertRequest,
  WsEnvelope,
} from "@/types/api";

export type NavSection =
  | "home"
  | "voice"
  | "settings"
  | "focus"
  | "tasks"
  | "activity"
  | "analytics"
  | "wellness"
  | "automation";

interface AppStore {
  activeSection: NavSection;
  connectionStatus: "connecting" | "connected" | "error";
  connectionError: string | null;
  wsConnected: boolean;
  client: InfinityApiClient | null;
  status: StatusResponse | null;
  voice: VoiceStateResponse | null;
  settings: SettingsResponse | null;
  apps: AppInfo[];
  discoveredApps: DiscoveredApp[];
  discoverBusy: boolean;
  browserProfiles: BrowserProfile[];
  gmailShortcuts: GmailShortcut[];
  websiteBookmarks: WebsiteBookmark[];
  folderBookmarks: FolderBookmark[];
  workflows: WorkflowDefinition[];
  workflowRunningId: string | null;
  liveWorkflowSteps: WorkflowStepResult[];
  lastWorkflowRun: WorkflowRunResult | null;
  devices: AudioDeviceInfo[];
  activity: ActivityItem[];
  liveTranscripts: LiveTranscript[];
  autostartEnabled: boolean;
  lastNudgeAction: { nudgeId: string; actionId: string; at: string } | null;
  commandBusy: boolean;
  micTestBusy: boolean;
  micTestResult: MicTestResponse | null;
  micTestError: string | null;
  modelsDownloading: boolean;
  tasks: TaskItem[];
  taskSummary: TaskSummary | null;
  tasksLoading: boolean;
  syncStatus: SyncStatus | null;
  syncBusy: boolean;
  aiStatus: AIStatus | null;
  aiModels: AIModelInfo[];
  aiModelsBusy: boolean;
  aiBusy: boolean;
  pendingConfirmations: PendingConfirmation[];
  monitoringStatus: MonitoringStatus | null;
  activitySummary: DailyActivitySummary | null;
  activitySessions: ActivitySessionRecord[];
  activityRules: ActivityRuleRecord[];
  extensionRegistration: NativeHostRegistration | null;
  selectedActivityDate: string;
  monitoringLoading: boolean;
  notice: { kind: "info" | "success" | "error"; text: string } | null;

  setActiveSection: (section: NavSection) => void;
  clearNotice: () => void;
  initialize: () => Promise<void>;
  refreshStatus: () => Promise<void>;
  refreshTasks: (filters?: {
    status?: TaskStatus;
    priority?: TaskPriority;
    category?: TaskCategory;
    search?: string;
  }) => Promise<void>;
  createTask: (req: TaskCreateRequest) => Promise<void>;
  updateTask: (taskId: string, req: TaskUpdateRequest) => Promise<void>;
  completeTask: (taskId: string) => Promise<void>;
  reopenTask: (taskId: string) => Promise<void>;
  deleteTask: (taskId: string) => Promise<void>;
  refreshSyncStatus: () => Promise<void>;
  signInSync: (email: string, password: string) => Promise<void>;
  signOutSync: () => Promise<void>;
  triggerSyncNow: () => Promise<void>;
  exportLocalBundle: () => Promise<LocalDataExport | null>;
  purgeAllLocalTasks: () => Promise<void>;
  refreshAiStatus: () => Promise<void>;
  refreshAiModels: () => Promise<void>;
  saveAiKey: (apiKey: string, label?: string) => Promise<void>;
  activateAiKey: (keyId: string) => Promise<void>;
  removeAiKey: (keyId: string) => Promise<void>;
  deleteAiKey: () => Promise<void>;
  testAiConnection: () => Promise<void>;
  approveAiConfirmation: (confirmationId: string) => Promise<void>;
  rejectAiConfirmation: (confirmationId: string) => Promise<void>;
  refreshMonitoring: (filters?: {
    date?: string;
    kind?: ActivityKind;
    category?: ActivityCategory;
  }) => Promise<void>;
  grantMonitoringConsent: () => Promise<void>;
  pauseMonitoring: (minutes?: number | null) => Promise<void>;
  resumeMonitoring: () => Promise<void>;
  logManualActivity: (req: ManualActivityRequest) => Promise<void>;
  deleteActivitySession: (sessionId: string) => Promise<void>;
  saveActivityRule: (req: ActivityRuleUpsertRequest) => Promise<void>;
  deleteActivityRule: (ruleId: string) => Promise<void>;
  registerBrowserExtension: (
    extensionId: string,
    registerChrome?: boolean,
    registerEdge?: boolean,
  ) => Promise<void>;
  purgeActivityHistory: () => Promise<void>;
  refreshAutomation: () => Promise<void>;
  refreshDevices: () => Promise<void>;
  saveApp: (req: AppUpsertRequest) => Promise<void>;
  removeApp: (name: string) => Promise<void>;
  scanInstalledApps: () => Promise<void>;
  saveGmailShortcut: (req: GmailShortcutUpsertRequest) => Promise<void>;
  removeGmailShortcut: (id: string) => Promise<void>;
  launchGmailShortcut: (id: string) => Promise<void>;
  saveWebsiteBookmark: (req: WebsiteBookmarkUpsertRequest) => Promise<void>;
  removeWebsiteBookmark: (id: string) => Promise<void>;
  launchWebsiteBookmark: (id: string) => Promise<void>;
  launchBrowserProfile: (req: OpenBrowserProfileRequest) => Promise<void>;
  refreshBrowserProfiles: () => Promise<void>;
  saveFolderBookmark: (req: FolderBookmarkUpsertRequest) => Promise<void>;
  removeFolderBookmark: (id: string) => Promise<void>;
  launchFolderBookmark: (id: string) => Promise<void>;
  saveWorkflow: (req: WorkflowUpsertRequest) => Promise<void>;
  removeWorkflow: (id: string) => Promise<void>;
  installPlacementTemplate: (req?: PlacementTemplateRequest) => Promise<void>;
  executeWorkflow: (id: string) => Promise<void>;
  sendCommand: (text: string, speak?: boolean) => Promise<void>;
  startVoice: () => Promise<void>;
  stopVoice: () => Promise<void>;
  pauseVoice: () => Promise<void>;
  resumeVoice: () => Promise<void>;
  triggerPtt: () => Promise<void>;
  saveSettings: (patch: SettingsPatchRequest) => Promise<void>;
  toggleAutostart: (enabled: boolean) => Promise<void>;
  runMicTest: (device: number | string | null, seconds?: number) => Promise<void>;
  downloadModels: () => Promise<void>;
  handleWsMessage: (envelope: WsEnvelope) => void;
}

let activeSocket: InfinityEventSocket | null = null;
let unlistenNudgeAction: (() => void) | null = null;

function applyThemeClass(theme: "dark" | "light" | "system"): void {
  const root = document.documentElement;
  const prefersDark =
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  const useDark = theme === "dark" || (theme === "system" && prefersDark);
  root.classList.toggle("dark", useDark);
}

export const useAppStore = create<AppStore>((set, get) => ({
  activeSection: "home",
  connectionStatus: "connecting",
  connectionError: null,
  wsConnected: false,
  client: null,
  status: null,
  voice: null,
  settings: null,
  apps: [],
  discoveredApps: [],
  discoverBusy: false,
  browserProfiles: [],
  gmailShortcuts: [],
  websiteBookmarks: [],
  folderBookmarks: [],
  workflows: [],
  workflowRunningId: null,
  liveWorkflowSteps: [],
  lastWorkflowRun: null,
  devices: [],
  activity: [],
  liveTranscripts: [],
  autostartEnabled: false,
  lastNudgeAction: null,
  commandBusy: false,
  micTestBusy: false,
  micTestResult: null,
  micTestError: null,
  modelsDownloading: false,
  tasks: [],
  taskSummary: null,
  tasksLoading: false,
  syncStatus: null,
  syncBusy: false,
  aiStatus: null,
  aiModels: [],
  aiModelsBusy: false,
  aiBusy: false,
  pendingConfirmations: [],
  monitoringStatus: null,
  activitySummary: null,
  activitySessions: [],
  activityRules: [],
  extensionRegistration: null,
  selectedActivityDate: new Date().toLocaleDateString("en-CA"),
  monitoringLoading: false,
  notice: null,

  setActiveSection: (section) => set({ activeSection: section }),
  clearNotice: () => set({ notice: null }),

  initialize: async () => {
    set({ connectionStatus: "connecting", connectionError: null });
    try {
      const conn = await getBackendConnection();
      const client = new InfinityApiClient(conn);
      const [
        status,
        settings,
        apps,
        devices,
        autostartEnabled,
        workflows,
        shortcuts,
        browserProfiles,
        tasksRes,
        syncStatus,
        aiStatus,
        monitoringStatus,
        activitySummary,
        activitySessions,
        activityRules,
        extensionRegistration,
      ] = await Promise.all([
        client.getStatus(),
        client.getSettings(),
        client.getApps(),
        client.getAudioDevices().catch(() => [] as AudioDeviceInfo[]),
        getAutostartEnabled().catch(() => false),
        client.getWorkflows().catch(() => [] as WorkflowDefinition[]),
        client.getShortcuts().catch(() => ({
          gmail_shortcuts: [] as GmailShortcut[],
          website_bookmarks: [] as WebsiteBookmark[],
          folder_bookmarks: [] as FolderBookmark[],
        })),
        client.getBrowserProfiles().catch(() => [] as BrowserProfile[]),
        client.getTasks().catch(() => ({ tasks: [] as TaskItem[], summary: null })),
        client.getSyncStatus().catch(() => null as SyncStatus | null),
        client.getAiStatus().catch(() => null as AIStatus | null),
        client.getMonitoringStatus().catch(() => null as MonitoringStatus | null),
        client.getActivitySummary().catch(() => null as DailyActivitySummary | null),
        client
          .getActivitySessions({ date: new Date().toLocaleDateString("en-CA") })
          .catch(() => [] as ActivitySessionRecord[]),
        client.getActivityRules().catch(() => [] as ActivityRuleRecord[]),
        client.getExtensionRegistration().catch(() => null as NativeHostRegistration | null),
      ]);

      applyThemeClass(settings.desktop.theme);
      await setMinimizeToTray(settings.desktop.minimize_to_tray);

      set({
        client,
        status,
        voice: status.voice,
        settings,
        apps,
        devices,
        workflows,
        gmailShortcuts: shortcuts.gmail_shortcuts,
        websiteBookmarks: shortcuts.website_bookmarks ?? [],
        folderBookmarks: shortcuts.folder_bookmarks,
        browserProfiles,
        tasks: tasksRes.tasks,
        taskSummary: tasksRes.summary,
        syncStatus,
        aiStatus,
        pendingConfirmations: aiStatus?.pending_confirmations ?? [],
        monitoringStatus,
        activitySummary,
        activitySessions,
        activityRules,
        extensionRegistration,
        activity: status.recent_activity,
        autostartEnabled,
        connectionStatus: "connected",
      });

      if (activeSocket) {
        activeSocket.stop();
      }
      activeSocket = new InfinityEventSocket(conn, {
        onStatusChange: (connected) => set({ wsConnected: connected }),
        onMessage: (envelope) => get().handleWsMessage(envelope),
      });
      activeSocket.start();

      if (unlistenNudgeAction) {
        unlistenNudgeAction();
      }
      unlistenNudgeAction = await listenToEvent<{ nudgeId: string; actionId: string }>(
        "nudge:action",
        (payload) => {
          set({
            lastNudgeAction: {
              ...payload,
              at: new Date().toISOString(),
            },
            notice: {
              kind: "info",
              text: `Nudge action selected: "${payload.actionId}".`,
            },
          });
        },
      );
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to connect to Infinity backend.";
      set({ connectionStatus: "error", connectionError: message });
    }
  },

  refreshStatus: async () => {
    const client = get().client;
    if (!client) return;
    const status = await client.getStatus();
    set({ status, voice: status.voice, activity: status.recent_activity });
  },

  refreshTasks: async (filters) => {
    const client = get().client;
    if (!client) return;
    set({ tasksLoading: true });
    try {
      const res = await client.getTasks(filters);
      set({ tasks: res.tasks, taskSummary: res.summary });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to load tasks.",
        },
      });
    } finally {
      set({ tasksLoading: false });
    }
  },

  createTask: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      const created = await client.createTask(req);
      await get().refreshTasks();
      set({ notice: { kind: "success", text: `Added task "${created.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to create task.",
        },
      });
    }
  },

  updateTask: async (taskId, req) => {
    const client = get().client;
    if (!client) return;
    try {
      const updated = await client.updateTask(taskId, req);
      await get().refreshTasks();
      set({ notice: { kind: "success", text: `Updated task "${updated.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to update task.",
        },
      });
    }
  },

  completeTask: async (taskId) => {
    const client = get().client;
    if (!client) return;
    try {
      const done = await client.completeTask(taskId);
      await get().refreshTasks();
      set({ notice: { kind: "success", text: `Completed "${done.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to complete task.",
        },
      });
    }
  },

  reopenTask: async (taskId) => {
    const client = get().client;
    if (!client) return;
    try {
      const reopened = await client.reopenTask(taskId);
      await get().refreshTasks();
      set({ notice: { kind: "info", text: `Reopened "${reopened.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to reopen task.",
        },
      });
    }
  },

  deleteTask: async (taskId) => {
    const client = get().client;
    if (!client) return;
    try {
      const removed = await client.deleteTask(taskId);
      await get().refreshTasks();
      set({ notice: { kind: "info", text: `Deleted "${removed.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to delete task.",
        },
      });
    }
  },

  refreshSyncStatus: async () => {
    const client = get().client;
    if (!client) return;
    const syncStatus = await client.getSyncStatus();
    set({ syncStatus });
  },

  signInSync: async (email, password) => {
    const client = get().client;
    if (!client) return;
    set({ syncBusy: true, notice: null });
    try {
      const syncStatus = await client.syncLogin(email, password);
      await get().refreshTasks();
      set({
        syncStatus,
        notice: { kind: "success", text: `Signed in as ${syncStatus.user_email ?? email}.` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Supabase sign-in failed.",
        },
      });
    } finally {
      set({ syncBusy: false });
    }
  },

  signOutSync: async () => {
    const client = get().client;
    if (!client) return;
    set({ syncBusy: true });
    try {
      const syncStatus = await client.syncLogout();
      set({
        syncStatus,
        notice: { kind: "info", text: "Signed out of cloud sync. Local tasks were kept." },
      });
    } finally {
      set({ syncBusy: false });
    }
  },

  triggerSyncNow: async () => {
    const client = get().client;
    if (!client) return;
    set({ syncBusy: true });
    try {
      const syncStatus = await client.syncNow();
      await get().refreshTasks();
      set({
        syncStatus,
        notice: {
          kind: syncStatus.state === "error" || syncStatus.state === "offline" ? "error" : "success",
          text: syncStatus.last_error
            ? `Sync status (${syncStatus.state}): ${syncStatus.last_error}`
            : "Cloud sync completed.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Cloud sync failed.",
        },
      });
    } finally {
      set({ syncBusy: false });
    }
  },

  exportLocalBundle: async () => {
    const client = get().client;
    if (!client) return null;
    try {
      const bundle = await client.exportLocalData();
      set({ notice: { kind: "success", text: `Exported ${bundle.tasks.length} local task(s).` } });
      return bundle;
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to export local data.",
        },
      });
      return null;
    }
  },

  purgeAllLocalTasks: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const res = await client.purgeLocalTasks();
      set({
        tasks: [],
        taskSummary: res.summary,
        notice: { kind: "info", text: `Deleted ${res.deleted_count} local task(s).` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to delete local tasks.",
        },
      });
    }
  },

  refreshAutomation: async () => {
    const client = get().client;
    if (!client) return;
    const [apps, workflows, shortcuts, browserProfiles] = await Promise.all([
      client.getApps(),
      client.getWorkflows(),
      client.getShortcuts(),
      client.getBrowserProfiles().catch(() => [] as BrowserProfile[]),
    ]);
    set({
      apps,
      workflows,
      gmailShortcuts: shortcuts.gmail_shortcuts,
      websiteBookmarks: shortcuts.website_bookmarks ?? [],
      folderBookmarks: shortcuts.folder_bookmarks,
      browserProfiles,
    });
  },

  refreshBrowserProfiles: async () => {
    const client = get().client;
    if (!client) return;
    const browserProfiles = await client.getBrowserProfiles();
    set({
      browserProfiles,
      notice: { kind: "info", text: `Refreshed ${browserProfiles.length} browser profile(s).` },
    });
  },

  launchBrowserProfile: async (req) => {
    const client = get().client;
    if (!client) return;
    const res = await client.openBrowserProfile(req);
    set({ notice: { kind: res.success ? "success" : "error", text: res.message } });
  },

  saveWebsiteBookmark: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertWebsiteBookmark(req);
      const shortcuts = await client.getShortcuts();
      set({
        websiteBookmarks: shortcuts.website_bookmarks ?? [],
        notice: { kind: "success", text: `Saved website bookmark "${req.name}".` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save website bookmark.",
        },
      });
    }
  },

  removeWebsiteBookmark: async (id) => {
    const client = get().client;
    if (!client) return;
    await client.deleteWebsiteBookmark(id);
    const shortcuts = await client.getShortcuts();
    set({ websiteBookmarks: shortcuts.website_bookmarks ?? [] });
  },

  launchWebsiteBookmark: async (id) => {
    const client = get().client;
    if (!client) return;
    const res = await client.openWebsiteBookmark(id);
    set({ notice: { kind: res.success ? "success" : "error", text: res.message } });
  },

  saveApp: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertApp(req);
      const apps = await client.getApps();
      set({ apps, notice: { kind: "success", text: `Saved app "${req.name}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save application.",
        },
      });
    }
  },

  removeApp: async (name) => {
    const client = get().client;
    if (!client) return;
    try {
      const res = await client.deleteApp(name);
      const apps = await client.getApps();
      set({ apps, notice: { kind: "info", text: res.message } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to remove application.",
        },
      });
    }
  },

  scanInstalledApps: async () => {
    const client = get().client;
    if (!client) return;
    set({ discoverBusy: true, notice: null });
    try {
      const discoveredApps = await client.discoverApps(true);
      set({
        discoveredApps,
        notice: { kind: "info", text: `Found ${discoveredApps.length} installed app(s).` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "App discovery failed.",
        },
      });
    } finally {
      set({ discoverBusy: false });
    }
  },

  saveGmailShortcut: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertGmailShortcut(req);
      const shortcuts = await client.getShortcuts();
      set({
        gmailShortcuts: shortcuts.gmail_shortcuts,
        notice: { kind: "success", text: `Saved Gmail shortcut "${req.name}".` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save Gmail shortcut.",
        },
      });
    }
  },

  removeGmailShortcut: async (id) => {
    const client = get().client;
    if (!client) return;
    await client.deleteGmailShortcut(id);
    const shortcuts = await client.getShortcuts();
    set({ gmailShortcuts: shortcuts.gmail_shortcuts });
  },

  launchGmailShortcut: async (id) => {
    const client = get().client;
    if (!client) return;
    const res = await client.openGmailShortcut(id);
    set({ notice: { kind: res.success ? "success" : "error", text: res.message } });
  },

  saveFolderBookmark: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertFolderBookmark(req);
      const shortcuts = await client.getShortcuts();
      set({
        folderBookmarks: shortcuts.folder_bookmarks,
        notice: { kind: "success", text: `Saved folder bookmark "${req.name}".` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save folder bookmark.",
        },
      });
    }
  },

  removeFolderBookmark: async (id) => {
    const client = get().client;
    if (!client) return;
    await client.deleteFolderBookmark(id);
    const shortcuts = await client.getShortcuts();
    set({ folderBookmarks: shortcuts.folder_bookmarks });
  },

  launchFolderBookmark: async (id) => {
    const client = get().client;
    if (!client) return;
    const res = await client.openFolderBookmark(id);
    set({ notice: { kind: res.success ? "success" : "error", text: res.message } });
  },

  saveWorkflow: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertWorkflow(req);
      const workflows = await client.getWorkflows();
      set({
        workflows,
        notice: { kind: "success", text: `Saved workflow "${req.name}".` },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save workflow.",
        },
      });
    }
  },

  removeWorkflow: async (id) => {
    const client = get().client;
    if (!client) return;
    await client.deleteWorkflow(id);
    const workflows = await client.getWorkflows();
    set({ workflows, notice: { kind: "info", text: "Workflow deleted." } });
  },

  installPlacementTemplate: async (req = {}) => {
    const client = get().client;
    if (!client) return;
    const wf = await client.createPlacementTemplate(req);
    const workflows = await client.getWorkflows();
    set({
      workflows,
      notice: { kind: "success", text: `Created starter workflow "${wf.name}".` },
    });
  },

  executeWorkflow: async (id) => {
    const client = get().client;
    if (!client) return;
    set({ workflowRunningId: id, liveWorkflowSteps: [], notice: null });
    try {
      const result = await client.runWorkflow(id);
      set({
        lastWorkflowRun: result,
        liveWorkflowSteps: result.steps,
        notice: { kind: result.success ? "success" : "error", text: result.message },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Workflow run failed.",
        },
      });
    } finally {
      set({ workflowRunningId: null });
    }
  },

  refreshDevices: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const devices = await client.getAudioDevices();
      set({ devices });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Unable to list microphones.",
        },
      });
    }
  },

  sendCommand: async (text, speak = false) => {
    const client = get().client;
    const trimmed = text.trim();
    if (!client || !trimmed) return;
    set({ commandBusy: true, notice: null });
    try {
      const res = await client.runCommand(trimmed, speak);
      if (!res.success) {
        set({ notice: { kind: "info", text: res.message } });
      }
      const pending = res.data?.pending_confirmation as PendingConfirmation | undefined;
      if (pending) {
        set((state) => ({
          pendingConfirmations: [
            ...state.pendingConfirmations.filter((item) => item.id !== pending.id),
            pending,
          ],
        }));
      }
      await get().refreshStatus();
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Command execution failed.",
        },
      });
    } finally {
      set({ commandBusy: false });
    }
  },

  startVoice: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const res = await client.startVoice();
      set({ voice: res.voice, notice: { kind: "info", text: res.message } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Unable to start voice assistant.",
        },
      });
    }
  },

  stopVoice: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const res = await client.stopVoice();
      set({ voice: res.voice, notice: { kind: "info", text: res.message } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Unable to stop voice assistant.",
        },
      });
    }
  },

  pauseVoice: async () => {
    const client = get().client;
    if (!client) return;
    const res = await client.pauseVoice();
    set({ voice: res.voice });
  },

  resumeVoice: async () => {
    const client = get().client;
    if (!client) return;
    const res = await client.resumeVoice();
    set({ voice: res.voice });
  },

  triggerPtt: async () => {
    const client = get().client;
    if (!client) return;
    const res = await client.triggerPtt();
    set({
      voice: res.voice,
      notice: res.accepted ? null : { kind: "info", text: res.message },
    });
  },

  saveSettings: async (patch) => {
    const client = get().client;
    if (!client) return;
    try {
      const updated = await client.patchSettings(patch);
      applyThemeClass(updated.desktop.theme);
      await setMinimizeToTray(updated.desktop.minimize_to_tray);
      const aiStatus = await client.getAiStatus().catch(() => get().aiStatus);
      set({
        settings: updated,
        aiStatus,
        pendingConfirmations: aiStatus?.pending_confirmations ?? get().pendingConfirmations,
        notice: {
          kind: "success",
          text: updated.restart_required_for_voice
            ? "Settings saved. Restart voice listening to apply audio/model changes."
            : "Settings saved.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save settings.",
        },
      });
    }
  },

  toggleAutostart: async (enabled) => {
    try {
      const actual = await setAutostartEnabled(enabled);
      set({
        autostartEnabled: actual,
        notice: {
          kind: "success",
          text: actual ? "Infinity will start with Windows." : "Windows startup disabled.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Unable to update Windows autostart.",
        },
      });
    }
  },

  runMicTest: async (device, seconds = 3.0) => {
    const client = get().client;
    if (!client) return;
    set({ micTestBusy: true, micTestError: null, micTestResult: null });
    try {
      const result = await client.runMicTest(device, seconds);
      set({ micTestResult: result });
    } catch (err) {
      set({
        micTestError: err instanceof Error ? err.message : "Microphone test failed.",
      });
    } finally {
      set({ micTestBusy: false });
    }
  },

  downloadModels: async () => {
    const client = get().client;
    if (!client) return;
    set({ modelsDownloading: true, notice: null });
    try {
      const res = await client.downloadModels();
      await get().refreshStatus();
      set({ notice: { kind: "success", text: res.message } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Model download failed.",
        },
      });
    } finally {
      set({ modelsDownloading: false });
    }
  },

  refreshAiStatus: async () => {
    const client = get().client;
    if (!client) return;
    const aiStatus = await client.getAiStatus();
    set({ aiStatus, pendingConfirmations: aiStatus.pending_confirmations });
  },

  refreshAiModels: async () => {
    const client = get().client;
    if (!client) return;
    set({ aiModelsBusy: true });
    try {
      const aiModels = await client.getAiModels();
      set({
        aiModels,
        notice:
          aiModels.length > 0
            ? { kind: "success", text: `Loaded ${aiModels.length} available Gemini models.` }
            : { kind: "info", text: "No Gemini text models were returned for this key." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to load Gemini models.",
        },
      });
    } finally {
      set({ aiModelsBusy: false });
    }
  },

  saveAiKey: async (apiKey, label = "") => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const aiStatus = await client.saveAiKey(apiKey, label);
      const aiModels = await client.getAiModels().catch(() => [] as AIModelInfo[]);
      set({
        aiStatus,
        aiModels,
        pendingConfirmations: aiStatus.pending_confirmations,
        notice: {
          kind: "success",
          text: "Gemini API key added and set as active in Windows Credential Manager.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to save Gemini API key.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  activateAiKey: async (keyId) => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const aiStatus = await client.activateAiKey(keyId);
      set({
        aiStatus,
        notice: { kind: "success", text: "Switched active Gemini API key." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to switch Gemini API key.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  removeAiKey: async (keyId) => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const aiStatus = await client.removeAiKey(keyId);
      const aiModels = aiStatus.api_key_configured ? get().aiModels : [];
      set({
        aiStatus,
        aiModels,
        notice: { kind: "info", text: "Removed Gemini API key from pool." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to remove Gemini API key.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  deleteAiKey: async () => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const aiStatus = await client.deleteAiKey();
      set({
        aiStatus,
        aiModels: [],
        notice: { kind: "info", text: "Removed Gemini API key from Windows Credential Manager." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to remove Gemini API key.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  testAiConnection: async () => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const res = await client.testAiConnection();
      const ai = res.data?.ai as AIStatus | undefined;
      if (!res.success) {
        const aiModels = await client.getAiModels().catch(() => get().aiModels);
        set((state) => ({
          aiStatus: ai ?? state.aiStatus,
          aiModels,
          notice: { kind: "error", text: res.message },
        }));
      } else {
        set((state) => ({
          aiStatus: ai ?? state.aiStatus,
          notice: { kind: "success", text: res.message },
        }));
      }
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Gemini connection test failed.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  approveAiConfirmation: async (confirmationId) => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const res = await client.approveAiConfirmation(confirmationId);
      set((state) => ({
        pendingConfirmations: state.pendingConfirmations.filter((c) => c.id !== confirmationId),
        notice: { kind: res.success ? "success" : "info", text: res.message },
      }));
      await get().refreshStatus();
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to approve action.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  rejectAiConfirmation: async (confirmationId) => {
    const client = get().client;
    if (!client) return;
    set({ aiBusy: true, notice: null });
    try {
      const res = await client.rejectAiConfirmation(confirmationId);
      set((state) => ({
        pendingConfirmations: state.pendingConfirmations.filter((c) => c.id !== confirmationId),
        notice: { kind: "info", text: res.message },
      }));
      await get().refreshStatus();
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to cancel action.",
        },
      });
    } finally {
      set({ aiBusy: false });
    }
  },

  refreshMonitoring: async (filters) => {
    const client = get().client;
    if (!client) return;
    const targetDate = filters?.date ?? get().selectedActivityDate;
    set({ monitoringLoading: true, selectedActivityDate: targetDate });
    try {
      const [monitoringStatus, activitySummary, activitySessions, activityRules, extensionRegistration] =
        await Promise.all([
          client.getMonitoringStatus(),
          client.getActivitySummary(targetDate),
          client.getActivitySessions({
            date: targetDate,
            kind: filters?.kind,
            category: filters?.category,
          }),
          client.getActivityRules(),
          client.getExtensionRegistration(),
        ]);
      set({
        monitoringStatus,
        activitySummary,
        activitySessions,
        activityRules,
        extensionRegistration,
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to load activity data.",
        },
      });
    } finally {
      set({ monitoringLoading: false });
    }
  },

  grantMonitoringConsent: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const [monitoringStatus, settings] = await Promise.all([
        client.grantMonitoringConsent(),
        client.getSettings(),
      ]);
      set({
        monitoringStatus,
        settings,
        notice: { kind: "success", text: "Local activity monitoring enabled." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to enable monitoring.",
        },
      });
    }
  },

  pauseMonitoring: async (minutes) => {
    const client = get().client;
    if (!client) return;
    try {
      const monitoringStatus = await client.pauseMonitoring(minutes);
      set({
        monitoringStatus,
        notice: {
          kind: "info",
          text: minutes
            ? `Activity monitoring paused for ${minutes} minute(s).`
            : "Activity monitoring paused.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to pause monitoring.",
        },
      });
    }
  },

  resumeMonitoring: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const monitoringStatus = await client.resumeMonitoring();
      set({
        monitoringStatus,
        notice: { kind: "success", text: "Activity monitoring resumed." },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to resume monitoring.",
        },
      });
    }
  },

  logManualActivity: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.logManualActivity(req);
      await get().refreshMonitoring();
      set({ notice: { kind: "success", text: `Logged "${req.title}".` } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to log activity.",
        },
      });
    }
  },

  deleteActivitySession: async (sessionId) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.deleteActivitySession(sessionId);
      await get().refreshMonitoring();
      set({ notice: { kind: "info", text: "Activity entry removed." } });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to remove activity entry.",
        },
      });
    }
  },

  saveActivityRule: async (req) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.upsertActivityRule(req);
      await get().refreshMonitoring();
      set({
        notice: {
          kind: "success",
          text: `Updated "${req.pattern}" category to ${req.category}.`,
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to update category rule.",
        },
      });
    }
  },

  deleteActivityRule: async (ruleId) => {
    const client = get().client;
    if (!client) return;
    try {
      await client.deleteActivityRule(ruleId);
      await get().refreshMonitoring();
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to remove rule.",
        },
      });
    }
  },

  registerBrowserExtension: async (extensionId, registerChrome = true, registerEdge = true) => {
    const client = get().client;
    if (!client) return;
    try {
      const reg = await client.registerExtension({
        extension_id: extensionId,
        register_chrome: registerChrome,
        register_edge: registerEdge,
      });
      const monitoringStatus = await client.getMonitoringStatus();
      set({
        extensionRegistration: reg,
        monitoringStatus,
        notice: {
          kind: "success",
          text: "Browser Native Messaging host registered in HKCU.",
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to register browser extension.",
        },
      });
    }
  },

  purgeActivityHistory: async () => {
    const client = get().client;
    if (!client) return;
    try {
      const res = await client.purgeActivityHistory();
      set({
        activitySummary: res.summary,
        activitySessions: [],
        notice: {
          kind: "info",
          text: `Cleared ${res.deleted_count} local activity entries.`,
        },
      });
    } catch (err) {
      set({
        notice: {
          kind: "error",
          text: err instanceof Error ? err.message : "Failed to clear activity history.",
        },
      });
    }
  },

  handleWsMessage: (envelope) => {
    const data = envelope.data ?? {};
    if (envelope.type === "auth.ok") {
      const voice = data.voice as VoiceStateResponse | undefined;
      const recent = data.recent_activity as ActivityItem[] | undefined;
      const summary = data.tasks_summary as TaskSummary | undefined;
      const sync = data.sync_status as SyncStatus | undefined;
      const ai = data.ai_status as AIStatus | undefined;
      const monitoringStatus = data.monitoring_status as MonitoringStatus | undefined;
      set((state) => ({
        voice: voice ?? state.voice,
        activity: recent ?? state.activity,
        taskSummary: summary ?? state.taskSummary,
        syncStatus: sync ?? state.syncStatus,
        aiStatus: ai ?? state.aiStatus,
        pendingConfirmations: ai?.pending_confirmations ?? state.pendingConfirmations,
        monitoringStatus: monitoringStatus ?? state.monitoringStatus,
      }));
      return;
    }

    if (envelope.type === "ai.confirmation_required") {
      const item = data as unknown as PendingConfirmation;
      if (item?.id) {
        set((state) => ({
          pendingConfirmations: [
            ...state.pendingConfirmations.filter((c) => c.id !== item.id),
            item,
          ],
        }));
      }
      return;
    }

    if (envelope.type === "ai.confirmation_resolved") {
      const id = String(data.id ?? "");
      if (id) {
        set((state) => ({
          pendingConfirmations: state.pendingConfirmations.filter((c) => c.id !== id),
        }));
      }
      return;
    }

    if (envelope.type === "tasks.updated") {
      const summary = data.summary as TaskSummary | undefined;
      if (summary) {
        set({ taskSummary: summary });
      }
      void get().refreshTasks();
      return;
    }

    if (envelope.type === "sync.status_changed") {
      const nextSync = data as unknown as SyncStatus;
      if (nextSync && typeof nextSync.state === "string") {
        set({ syncStatus: nextSync });
      }
      return;
    }

    if (envelope.type === "voice.state_changed") {
      const nextState = data.state as VoiceLifecycleStatus | undefined;
      const error = (data.error as string | undefined) ?? null;
      if (nextState) {
        set((state) => {
          if (!state.voice) return state;
          const running = !["standby", "stopped", "error"].includes(nextState);
          return {
            voice: {
              ...state.voice,
              state: nextState,
              running,
              error: nextState === "error" ? error : null,
            },
          };
        });
      }
      return;
    }

    if (envelope.type === "voice.transcription") {
      const transcript: LiveTranscript = {
        text: String(data.text ?? ""),
        avg_logprob: Number(data.avg_logprob ?? 0),
        no_speech_prob: Number(data.no_speech_prob ?? 0),
        is_low_confidence: Boolean(data.is_low_confidence),
        timestamp: envelope.timestamp ?? new Date().toISOString(),
      };
      set((state) => ({
        liveTranscripts: [transcript, ...state.liveTranscripts].slice(0, 30),
      }));
      return;
    }

    if (envelope.type === "voice.response") {
      const item = data.activity as ActivityItem | undefined;
      if (item) {
        set((state) => {
          const exists = state.activity.some((entry) => entry.id === item.id);
          if (exists) return state;
          return { activity: [item, ...state.activity].slice(0, 100) };
        });
      }
      return;
    }

    if (envelope.type === "settings.updated") {
      const updated = data as unknown as SettingsResponse;
      if (updated?.desktop) {
        applyThemeClass(updated.desktop.theme);
        set({ settings: updated });
      }
      return;
    }

    if (envelope.type === "workflow.started") {
      const wfId = String(data.workflow_id ?? "");
      set({ workflowRunningId: wfId || null, liveWorkflowSteps: [] });
      return;
    }

    if (envelope.type === "workflow.step_completed") {
      const step = data.step as WorkflowStepResult | undefined;
      if (step) {
        set((state) => ({
          liveWorkflowSteps: [
            ...state.liveWorkflowSteps.filter((s) => s.index !== step.index),
            step,
          ].sort((a, b) => a.index - b.index),
        }));
      }
      return;
    }

    if (envelope.type === "monitoring.status_changed") {
      const nextMon = data as unknown as MonitoringStatus;
      if (nextMon && typeof nextMon.consent_granted === "boolean") {
        set({ monitoringStatus: nextMon });
      }
      return;
    }

    if (envelope.type === "monitoring.activity_updated") {
      const nextMon = data.status as MonitoringStatus | undefined;
      if (nextMon) {
        set({ monitoringStatus: nextMon });
      }
      if (get().activeSection === "activity" || get().activeSection === "home") {
        void get().refreshMonitoring();
      }
      return;
    }

    if (envelope.type === "workflow.completed") {
      const result = data as unknown as WorkflowRunResult;
      if (result?.run_id) {
        set({
          workflowRunningId: null,
          lastWorkflowRun: result,
          liveWorkflowSteps: result.steps ?? [],
        });
      }
    }
  },
}));
