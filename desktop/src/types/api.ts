export type VoiceLifecycleStatus =
  | "standby"
  | "loading"
  | "idle"
  | "capturing"
  | "transcribing"
  | "processing"
  | "speaking"
  | "paused"
  | "stopped"
  | "error";

export interface BackendConnection {
  base_url: string;
  ws_url: string;
  token: string;
  port: number;
}

export interface VoiceStateResponse {
  state: VoiceLifecycleStatus;
  running: boolean;
  stt_model: string;
  stt_device: string;
  stt_compute_type: string;
  tts_engine: string;
  wake_word_engine: "stt" | "openwakeword";
  error: string | null;
}

export interface VoiceActionResponse {
  accepted: boolean;
  message: string;
  voice: VoiceStateResponse;
}

export interface ActivityItem {
  id: string;
  timestamp: string;
  source: "voice" | "text" | "system";
  input_text: string | null;
  response_text: string;
  intent: string;
  success: boolean;
}

export interface StatusResponse {
  app: string;
  version: string;
  environment: "development" | "production";
  uptime_s: number;
  config_file: string;
  apps_file: string;
  data_dir: string;
  log_dir: string;
  model_dir: string;
  voice: VoiceStateResponse;
  models: Record<string, boolean>;
  recent_activity: ActivityItem[];
}

export interface CommandResponse {
  success: boolean;
  message: string;
  intent: string;
  control: "pause" | "shutdown" | null;
  data: Record<string, unknown>;
}

export type BrowserKind = "chrome" | "edge";

export interface AppInfo {
  name: string;
  aliases: string[];
  category: "productive" | "learning" | "entertainment" | "neutral" | "unknown";
  launch_type: "exe" | "aumid" | "uri";
  target?: string;
  args?: string[];
  automation_allowed: boolean;
  verify?: "process" | "none";
  source?: "default" | "user";
  is_override?: boolean;
}

export interface AppUpsertRequest {
  name: string;
  aliases?: string[];
  category?: "productive" | "learning" | "entertainment" | "neutral" | "unknown";
  launch_type: "exe" | "aumid" | "uri";
  target: string;
  args?: string[];
  automation_allowed?: boolean;
  verify?: "process" | "none";
}

export interface DeleteResponse {
  deleted: boolean;
  message: string;
}

export interface ActionResultResponse {
  success: boolean;
  message: string;
  data: Record<string, unknown>;
}

export interface DiscoveredApp {
  name: string;
  launch_type: "exe" | "aumid";
  target: string;
  source: "start_menu" | "store";
  already_registered: boolean;
}

export interface BrowserProfile {
  browser: BrowserKind;
  directory: string;
  display_name: string;
  email: string | null;
}

export interface GmailShortcut {
  id: string;
  name: string;
  aliases: string[];
  browser: BrowserKind;
  profile_directory: string | null;
  account_index: number;
}

export interface WebsiteBookmark {
  id: string;
  name: string;
  aliases: string[];
  url: string;
  browser: BrowserKind;
  profile_directory: string | null;
}

export interface FolderBookmark {
  id: string;
  name: string;
  aliases: string[];
  path: string;
}

export interface ShortcutsResponse {
  gmail_shortcuts: GmailShortcut[];
  website_bookmarks: WebsiteBookmark[];
  folder_bookmarks: FolderBookmark[];
}

export interface GmailShortcutUpsertRequest {
  id?: string;
  name: string;
  aliases?: string[];
  browser: BrowserKind;
  profile_directory?: string | null;
  account_index: number;
}

export interface WebsiteBookmarkUpsertRequest {
  id?: string;
  name: string;
  aliases?: string[];
  url: string;
  browser: BrowserKind;
  profile_directory?: string | null;
}

export interface OpenBrowserProfileRequest {
  browser: BrowserKind;
  profile_directory?: string | null;
  open_gmail?: boolean;
  account_index?: number;
}

export interface FolderBookmarkUpsertRequest {
  id?: string;
  name: string;
  aliases?: string[];
  path: string;
}

export type WorkflowStep =
  | { type: "open_app"; app_name: string; label?: string | null }
  | {
      type: "open_browser_profile";
      browser: BrowserKind;
      profile_directory?: string | null;
      urls: string[];
      label?: string | null;
    }
  | {
      type: "open_gmail";
      account_index: number;
      browser: BrowserKind;
      profile_directory?: string | null;
      label?: string | null;
    }
  | { type: "open_folder"; path: string; label?: string | null }
  | { type: "open_file"; path: string; label?: string | null }
  | { type: "wait"; seconds: number; label?: string | null };

export interface WorkflowDefinition {
  id: string;
  name: string;
  aliases: string[];
  description: string;
  stop_on_error: boolean;
  steps: WorkflowStep[];
}

export interface WorkflowUpsertRequest {
  id?: string;
  name: string;
  aliases?: string[];
  description?: string;
  stop_on_error?: boolean;
  steps: WorkflowStep[];
}

export interface PlacementTemplateRequest {
  profile_directory?: string | null;
  gmail_account_index?: number;
  workspace_folder?: string;
}

export interface WorkflowStepResult {
  index: number;
  type: string;
  label: string;
  status: "passed" | "failed" | "skipped";
  verified: boolean;
  message: string;
  duration_ms: number;
}

export interface WorkflowRunResult {
  run_id: string;
  workflow_id: string;
  workflow_name: string;
  success: boolean;
  message: string;
  started_at: string;
  finished_at: string;
  total_steps: number;
  passed_steps: number;
  failed_steps: number;
  skipped_steps: number;
  steps: WorkflowStepResult[];
}

export interface AudioDeviceInfo {
  index: number;
  name: string;
  max_input_channels: number;
  default_samplerate: number;
  host_api: string;
  is_default: boolean;
}

export interface MicTestResponse {
  capture_rate: number;
  frames_captured: number;
  rms: number;
  rms_dbfs: number;
  peak: number;
  peak_dbfs: number;
  max_vad_prob: number;
  speech_frames: number;
  total_frames: number;
  vad_threshold: number;
  transcript: string;
  avg_logprob: number;
  no_speech_prob: number;
  is_low_confidence: boolean;
  stt_model: string;
  stt_device: string;
  warning: string | null;
}

export interface ModelsStatusResponse {
  model_dir: string;
  models: Record<string, boolean>;
  all_ready: boolean;
}

export interface ModelDownloadResponse extends ModelsStatusResponse {
  message: string;
}

export interface VoiceSettingsView {
  input_device: number | string | null;
  wake_word_engine: "stt" | "openwakeword";
  wake_word_model: string;
  wake_phrases: string[];
  wake_word_threshold: number;
  wake_chime_enabled: boolean;
  vad_threshold: number;
  speech_start_ms: number;
  silence_end_ms: number;
  no_speech_timeout_s: number;
  max_utterance_s: number;
  stt_model: string;
  stt_device: "auto" | "cpu" | "cuda";
  stt_compute_type: string;
  stt_language: string;
  audio_normalize: boolean;
  tts_engine: "piper" | "sapi";
  piper_voice: string;
}

export interface DesktopSettingsView {
  theme: "dark" | "light" | "system";
  auto_start_voice: boolean;
  minimize_to_tray: boolean;
  notifications_enabled: boolean;
}

export interface SyncSettingsView {
  enabled: boolean;
  supabase_url: string;
  supabase_anon_key: string;
  auto_sync_interval_s: number;
}

export type AIConfirmationMode = "destructive" | "all";

export interface AISettingsView {
  enabled: boolean;
  model: string;
  confirmation_mode: AIConfirmationMode;
  max_plan_steps: number;
  timeout_s: number;
  temperature: number;
  privacy_notice_acknowledged: boolean;
}

export interface MonitoringSettingsView {
  consent_granted: boolean;
  enabled: boolean;
  track_window_titles: boolean;
  idle_threshold_s: number;
  min_session_s: number;
  browser_extension_enabled: boolean;
  browser_extension_id: string;
  retention_days: number;
}

export interface SettingsResponse {
  environment: "development" | "production";
  log_level: "DEBUG" | "INFO" | "WARNING" | "ERROR";
  voice: VoiceSettingsView;
  desktop: DesktopSettingsView;
  sync: SyncSettingsView;
  ai: AISettingsView;
  monitoring: MonitoringSettingsView;
  restart_required_for_voice: boolean;
}

export interface SettingsPatchRequest {
  log_level?: "DEBUG" | "INFO" | "WARNING" | "ERROR";
  voice?: Partial<{
    input_device: number | string | null;
    wake_word_engine: "stt" | "openwakeword";
    wake_word_threshold: number;
    wake_chime_enabled: boolean;
    vad_threshold: number;
    speech_start_ms: number;
    silence_end_ms: number;
    no_speech_timeout_s: number;
    max_utterance_s: number;
    stt_model: string;
    stt_device: "auto" | "cpu" | "cuda";
    audio_normalize: boolean;
    tts_engine: "piper" | "sapi";
    piper_voice: string;
  }>;
  desktop?: Partial<DesktopSettingsView>;
  sync?: Partial<SyncSettingsView>;
  ai?: Partial<AISettingsView>;
  monitoring?: Partial<MonitoringSettingsView>;
}

export interface PlannedAction {
  step_index: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  rationale: string;
  requires_confirmation: boolean;
}

export interface ExecutionStepResult {
  step_index: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  status:
    | "executed"
    | "awaiting_confirmation"
    | "confirmed"
    | "rejected"
    | "failed"
    | "skipped";
  success: boolean;
  message: string;
  data: Record<string, unknown>;
}

export interface PendingConfirmation {
  id: string;
  created_at: string;
  expires_at: string;
  original_prompt: string;
  summary: string;
  steps: PlannedAction[];
  current_step_index: number;
}

export interface AIModelInfo {
  id: string;
  display_name: string;
}

export interface AIKeyView {
  id: string;
  label: string;
  masked_key: string;
  active: boolean;
  in_cooldown: boolean;
}

export interface AIStatus {
  enabled: boolean;
  available: boolean;
  model: string;
  api_key_configured: boolean;
  active_key_id?: string | null;
  keys?: AIKeyView[];
  confirmation_mode: AIConfirmationMode;
  privacy_notice_acknowledged: boolean;
  pending_confirmations: PendingConfirmation[];
  last_error: string | null;
}

export type TaskStatus = "todo" | "in_progress" | "done";
export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type TaskCategory = "work" | "study" | "coding" | "personal" | "health" | "other";
export type TaskRecurrence = "none" | "daily";

export interface TaskItem {
  id: string;
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  category: TaskCategory;
  recurrence: TaskRecurrence;
  recurrence_date: string | null;
  due_at: string | null;
  estimated_minutes: number | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  sync_version: number;
}

export interface TaskSummary {
  total: number;
  todo: number;
  in_progress: number;
  completed: number;
  pending: number;
  overdue: number;
  completion_pct: number;
  by_priority: Record<TaskPriority, number>;
}

export interface TasksResponse {
  tasks: TaskItem[];
  summary: TaskSummary;
}

export interface TaskCreateRequest {
  title: string;
  description?: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  category?: TaskCategory;
  recurrence?: TaskRecurrence;
  due_at?: string | null;
  estimated_minutes?: number | null;
}

export interface TaskUpdateRequest {
  title?: string;
  description?: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  category?: TaskCategory;
  recurrence?: TaskRecurrence;
  due_at?: string | null;
  clear_due_at?: boolean;
  estimated_minutes?: number | null;
  clear_estimated_minutes?: boolean;
}

export type SyncStateName = "disabled" | "signed_out" | "idle" | "syncing" | "offline" | "error";

export interface SyncStatus {
  enabled: boolean;
  configured: boolean;
  authenticated: boolean;
  user_email: string | null;
  pending_outbox: number;
  last_sync_at: string | null;
  last_error: string | null;
  state: SyncStateName;
}

export interface LocalDataExport {
  schema_version: number;
  app_version: string;
  exported_at: string;
  tasks: TaskItem[];
  config: Record<string, unknown>;
  apps: Record<string, unknown>;
  automation: Record<string, unknown>;
  workflows: Record<string, unknown>;
}

export interface PurgeDataResponse {
  deleted_count: number;
  summary: TaskSummary;
}

export interface NudgeAction {
  id: string;
  label: string;
  primary?: boolean;
}

export interface NudgePayload {
  id: string;
  title: string;
  body: string;
  actions: NudgeAction[];
}

export interface LiveTranscript {
  text: string;
  avg_logprob: number;
  no_speech_prob: number;
  is_low_confidence: boolean;
  timestamp: string;
}

export interface WsEnvelope {
  type: string;
  timestamp?: string;
  data?: Record<string, unknown>;
}

export type ActivityKind = "app" | "website" | "manual";
export type ActivityCategory =
  | "productive"
  | "learning"
  | "entertainment"
  | "neutral"
  | "break"
  | "unknown";
export type RuleKind = "app" | "domain";

export interface MonitoringStatus {
  consent_granted: boolean;
  enabled: boolean;
  active: boolean;
  paused: boolean;
  paused_until: string | null;
  is_idle: boolean;
  idle_seconds: number;
  current_app: string | null;
  current_app_category: ActivityCategory | null;
  current_domain: string | null;
  current_domain_category: ActivityCategory | null;
  extension_connected: boolean;
  extension_last_seen: string | null;
  native_host_registered: boolean;
  track_window_titles: boolean;
  idle_threshold_s: number;
}

export interface SubjectDuration {
  subject: string;
  identifier: string;
  category: ActivityCategory;
  seconds: number;
}

export interface DailyActivitySummary {
  date: string;
  total_active_seconds: number;
  productive_seconds: number;
  learning_seconds: number;
  entertainment_seconds: number;
  neutral_seconds: number;
  break_seconds: number;
  unknown_seconds: number;
  manual_entries_count: number;
  top_apps: SubjectDuration[];
  top_domains: SubjectDuration[];
}

export interface ActivitySessionRecord {
  id: string;
  kind: ActivityKind;
  subject: string;
  identifier: string;
  category: ActivityCategory;
  browser: string | null;
  window_title: string | null;
  notes: string;
  started_at: string;
  ended_at: string;
  duration_seconds: number;
  created_at: string;
}

export interface ActivityRuleRecord {
  id: string;
  kind: RuleKind;
  pattern: string;
  category: ActivityCategory;
  updated_at: string;
}

export interface ManualActivityRequest {
  title: string;
  category: ActivityCategory;
  duration_minutes: number;
  started_at?: string | null;
  notes?: string;
}

export interface ActivityRuleUpsertRequest {
  kind: RuleKind;
  pattern: string;
  category: ActivityCategory;
  reclassify_existing?: boolean;
}

export interface NativeHostRegistration {
  host_name: string;
  registered: boolean;
  chrome_registered: boolean;
  edge_registered: boolean;
  manifest_path: string;
  launcher_path: string;
  extension_id: string;
}

export interface PurgeActivityResponse {
  deleted_count: number;
  summary: DailyActivitySummary;
}
