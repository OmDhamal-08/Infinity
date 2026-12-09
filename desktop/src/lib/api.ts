import type {
  ActionResultResponse,
  AIModelInfo,
  AIStatus,
  AppInfo,
  AppUpsertRequest,
  AudioDeviceInfo,
  BackendConnection,
  BrowserProfile,
  CommandResponse,
  DeleteResponse,
  DiscoveredApp,
  FolderBookmark,
  FolderBookmarkUpsertRequest,
  GmailShortcut,
  GmailShortcutUpsertRequest,
  MicTestResponse,
  ModelDownloadResponse,
  ModelsStatusResponse,
  OpenBrowserProfileRequest,
  PendingConfirmation,
  PlacementTemplateRequest,
  SettingsPatchRequest,
  SettingsResponse,
  ShortcutsResponse,
  StatusResponse,
  SyncStatus,
  TaskCategory,
  TaskCreateRequest,
  TaskItem,
  TaskPriority,
  TaskStatus,
  TasksResponse,
  TaskUpdateRequest,
  LocalDataExport,
  PurgeDataResponse,
  VoiceActionResponse,
  VoiceStateResponse,
  WebsiteBookmark,
  WebsiteBookmarkUpsertRequest,
  WorkflowDefinition,
  WorkflowRunResult,
  WorkflowUpsertRequest,
} from "@/types/api";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export class InfinityApiClient {
  private readonly conn: BackendConnection;

  constructor(conn: BackendConnection) {
    this.conn = conn;
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${this.conn.base_url}${path}`, {
      ...init,
      headers: {
        Authorization: `Bearer ${this.conn.token}`,
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });

    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const errBody = (await response.json()) as { detail?: string };
        if (errBody.detail) detail = errBody.detail;
      } catch {
        // Use fallback status text.
      }
      throw new ApiError(response.status, detail);
    }

    return (await response.json()) as T;
  }

  getStatus(): Promise<StatusResponse> {
    return this.request<StatusResponse>("/api/v1/status");
  }

  getApps(): Promise<AppInfo[]> {
    return this.request<AppInfo[]>("/api/v1/apps");
  }

  upsertApp(req: AppUpsertRequest): Promise<AppInfo> {
    return this.request<AppInfo>("/api/v1/apps", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  deleteApp(name: string): Promise<DeleteResponse> {
    return this.request<DeleteResponse>(`/api/v1/apps/${encodeURIComponent(name)}`, {
      method: "DELETE",
    });
  }

  discoverApps(includeStore = true): Promise<DiscoveredApp[]> {
    return this.request<DiscoveredApp[]>(
      `/api/v1/apps/discover?include_store=${includeStore ? "true" : "false"}`,
    );
  }

  getBrowserProfiles(): Promise<BrowserProfile[]> {
    return this.request<BrowserProfile[]>("/api/v1/browsers/profiles");
  }

  openBrowserProfile(req: OpenBrowserProfileRequest): Promise<ActionResultResponse> {
    return this.request<ActionResultResponse>("/api/v1/browsers/profiles/open", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  getShortcuts(): Promise<ShortcutsResponse> {
    return this.request<ShortcutsResponse>("/api/v1/shortcuts");
  }

  upsertWebsiteBookmark(req: WebsiteBookmarkUpsertRequest): Promise<WebsiteBookmark> {
    return this.request<WebsiteBookmark>("/api/v1/shortcuts/websites", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  deleteWebsiteBookmark(id: string): Promise<DeleteResponse> {
    return this.request<DeleteResponse>(`/api/v1/shortcuts/websites/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  }

  openWebsiteBookmark(id: string): Promise<ActionResultResponse> {
    return this.request<ActionResultResponse>(
      `/api/v1/shortcuts/websites/${encodeURIComponent(id)}/open`,
      { method: "POST" },
    );
  }

  upsertGmailShortcut(req: GmailShortcutUpsertRequest): Promise<GmailShortcut> {
    return this.request<GmailShortcut>("/api/v1/shortcuts/gmail", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  deleteGmailShortcut(id: string): Promise<DeleteResponse> {
    return this.request<DeleteResponse>(`/api/v1/shortcuts/gmail/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  }

  openGmailShortcut(id: string): Promise<ActionResultResponse> {
    return this.request<ActionResultResponse>(
      `/api/v1/shortcuts/gmail/${encodeURIComponent(id)}/open`,
      { method: "POST" },
    );
  }

  upsertFolderBookmark(req: FolderBookmarkUpsertRequest): Promise<FolderBookmark> {
    return this.request<FolderBookmark>("/api/v1/shortcuts/folders", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  deleteFolderBookmark(id: string): Promise<DeleteResponse> {
    return this.request<DeleteResponse>(`/api/v1/shortcuts/folders/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  }

  openFolderBookmark(id: string): Promise<ActionResultResponse> {
    return this.request<ActionResultResponse>(
      `/api/v1/shortcuts/folders/${encodeURIComponent(id)}/open`,
      { method: "POST" },
    );
  }

  getWorkflows(): Promise<WorkflowDefinition[]> {
    return this.request<WorkflowDefinition[]>("/api/v1/workflows");
  }

  upsertWorkflow(req: WorkflowUpsertRequest): Promise<WorkflowDefinition> {
    return this.request<WorkflowDefinition>("/api/v1/workflows", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  deleteWorkflow(id: string): Promise<DeleteResponse> {
    return this.request<DeleteResponse>(`/api/v1/workflows/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  }

  createPlacementTemplate(req: PlacementTemplateRequest = {}): Promise<WorkflowDefinition> {
    return this.request<WorkflowDefinition>("/api/v1/workflows/templates/placement", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  runWorkflow(id: string): Promise<WorkflowRunResult> {
    return this.request<WorkflowRunResult>(
      `/api/v1/workflows/${encodeURIComponent(id)}/run`,
      { method: "POST" },
    );
  }

  runCommand(text: string, speak = false): Promise<CommandResponse> {
    return this.request<CommandResponse>("/api/v1/commands", {
      method: "POST",
      body: JSON.stringify({ text, speak }),
    });
  }

  getVoiceState(): Promise<VoiceStateResponse> {
    return this.request<VoiceStateResponse>("/api/v1/voice/state");
  }

  startVoice(): Promise<VoiceActionResponse> {
    return this.request<VoiceActionResponse>("/api/v1/voice/start", { method: "POST" });
  }

  stopVoice(): Promise<VoiceActionResponse> {
    return this.request<VoiceActionResponse>("/api/v1/voice/stop", { method: "POST" });
  }

  pauseVoice(): Promise<VoiceActionResponse> {
    return this.request<VoiceActionResponse>("/api/v1/voice/pause", { method: "POST" });
  }

  resumeVoice(): Promise<VoiceActionResponse> {
    return this.request<VoiceActionResponse>("/api/v1/voice/resume", { method: "POST" });
  }

  triggerPtt(): Promise<VoiceActionResponse> {
    return this.request<VoiceActionResponse>("/api/v1/voice/ptt", { method: "POST" });
  }

  getAudioDevices(): Promise<AudioDeviceInfo[]> {
    return this.request<AudioDeviceInfo[]>("/api/v1/audio/devices");
  }

  runMicTest(device: number | string | null, seconds = 3.0): Promise<MicTestResponse> {
    return this.request<MicTestResponse>("/api/v1/audio/mic-test", {
      method: "POST",
      body: JSON.stringify({ device, seconds }),
    });
  }

  getModelsStatus(): Promise<ModelsStatusResponse> {
    return this.request<ModelsStatusResponse>("/api/v1/models/status");
  }

  downloadModels(): Promise<ModelDownloadResponse> {
    return this.request<ModelDownloadResponse>("/api/v1/models/download", { method: "POST" });
  }

  getSettings(): Promise<SettingsResponse> {
    return this.request<SettingsResponse>("/api/v1/settings");
  }

  patchSettings(patch: SettingsPatchRequest): Promise<SettingsResponse> {
    return this.request<SettingsResponse>("/api/v1/settings", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  }

  getTasks(filters?: {
    status?: TaskStatus;
    priority?: TaskPriority;
    category?: TaskCategory;
    search?: string;
  }): Promise<TasksResponse> {
    const params = new URLSearchParams();
    if (filters?.status) params.set("status", filters.status);
    if (filters?.priority) params.set("priority", filters.priority);
    if (filters?.category) params.set("category", filters.category);
    if (filters?.search?.trim()) params.set("search", filters.search.trim());
    const query = params.toString();
    return this.request<TasksResponse>(`/api/v1/tasks${query ? `?${query}` : ""}`);
  }

  createTask(req: TaskCreateRequest): Promise<TaskItem> {
    return this.request<TaskItem>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify(req),
    });
  }

  updateTask(taskId: string, req: TaskUpdateRequest): Promise<TaskItem> {
    return this.request<TaskItem>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
      method: "PATCH",
      body: JSON.stringify(req),
    });
  }

  completeTask(taskId: string): Promise<TaskItem> {
    return this.request<TaskItem>(`/api/v1/tasks/${encodeURIComponent(taskId)}/complete`, {
      method: "POST",
    });
  }

  reopenTask(taskId: string): Promise<TaskItem> {
    return this.request<TaskItem>(`/api/v1/tasks/${encodeURIComponent(taskId)}/reopen`, {
      method: "POST",
    });
  }

  deleteTask(taskId: string): Promise<TaskItem> {
    return this.request<TaskItem>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
      method: "DELETE",
    });
  }

  getSyncStatus(): Promise<SyncStatus> {
    return this.request<SyncStatus>("/api/v1/sync/status");
  }

  syncLogin(email: string, password: string): Promise<SyncStatus> {
    return this.request<SyncStatus>("/api/v1/sync/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  syncLogout(): Promise<SyncStatus> {
    return this.request<SyncStatus>("/api/v1/sync/logout", {
      method: "POST",
    });
  }

  syncNow(): Promise<SyncStatus> {
    return this.request<SyncStatus>("/api/v1/sync/now", {
      method: "POST",
    });
  }

  exportLocalData(): Promise<LocalDataExport> {
    return this.request<LocalDataExport>("/api/v1/data/export");
  }

  purgeLocalTasks(): Promise<PurgeDataResponse> {
    return this.request<PurgeDataResponse>("/api/v1/data/purge-tasks", {
      method: "POST",
      body: JSON.stringify({ confirm: true }),
    });
  }

  getAiStatus(): Promise<AIStatus> {
    return this.request<AIStatus>("/api/v1/ai/status");
  }

  saveAiKey(apiKey: string, label = ""): Promise<AIStatus> {
    return this.request<AIStatus>("/api/v1/ai/key", {
      method: "POST",
      body: JSON.stringify({ api_key: apiKey, label }),
    });
  }

  activateAiKey(keyId: string): Promise<AIStatus> {
    return this.request<AIStatus>(`/api/v1/ai/keys/${encodeURIComponent(keyId)}/activate`, {
      method: "POST",
    });
  }

  removeAiKey(keyId: string): Promise<AIStatus> {
    return this.request<AIStatus>(`/api/v1/ai/keys/${encodeURIComponent(keyId)}`, {
      method: "DELETE",
    });
  }

  deleteAiKey(): Promise<AIStatus> {
    return this.request<AIStatus>("/api/v1/ai/key", { method: "DELETE" });
  }

  testAiConnection(): Promise<ActionResultResponse> {
    return this.request<ActionResultResponse>("/api/v1/ai/test", { method: "POST" });
  }

  getAiModels(): Promise<AIModelInfo[]> {
    return this.request<AIModelInfo[]>("/api/v1/ai/models");
  }

  getAiConfirmations(): Promise<PendingConfirmation[]> {
    return this.request<PendingConfirmation[]>("/api/v1/ai/confirmations");
  }

  approveAiConfirmation(confirmationId: string): Promise<CommandResponse> {
    return this.request<CommandResponse>(
      `/api/v1/ai/confirmations/${encodeURIComponent(confirmationId)}/approve`,
      { method: "POST" },
    );
  }

  rejectAiConfirmation(confirmationId: string): Promise<CommandResponse> {
    return this.request<CommandResponse>(
      `/api/v1/ai/confirmations/${encodeURIComponent(confirmationId)}/reject`,
      { method: "POST" },
    );
  }
}
