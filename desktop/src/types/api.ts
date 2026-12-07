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

export interface AppInfo {
  name: string;
  aliases: string[];
  category: "productive" | "learning" | "entertainment" | "neutral" | "unknown";
  launch_type: "exe" | "aumid" | "uri";
  automation_allowed: boolean;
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

export interface SettingsResponse {
  environment: "development" | "production";
  log_level: "DEBUG" | "INFO" | "WARNING" | "ERROR";
  voice: VoiceSettingsView;
  desktop: DesktopSettingsView;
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
