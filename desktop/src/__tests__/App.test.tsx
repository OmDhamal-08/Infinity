import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "@/App";
import { InfinityApiClient } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import type { SettingsResponse, StatusResponse } from "@/types/api";

const MOCK_STATUS: StatusResponse = {
  app: "Infinity",
  version: "0.3.0",
  environment: "development",
  uptime_s: 12.4,
  config_file: "C:\\Users\\Test\\AppData\\Roaming\\Infinity\\config.toml",
  apps_file: "C:\\Users\\Test\\AppData\\Roaming\\Infinity\\apps.toml",
  data_dir: "C:\\Users\\Test\\AppData\\Local\\Infinity",
  log_dir: "C:\\Users\\Test\\AppData\\Local\\Infinity\\logs",
  model_dir: "C:\\Users\\Test\\AppData\\Local\\Infinity\\models",
  voice: {
    state: "standby",
    running: false,
    stt_model: "large-v3-turbo",
    stt_device: "cuda",
    stt_compute_type: "float16",
    tts_engine: "piper",
    wake_word_engine: "stt",
    error: null,
  },
  models: { "vad:silero_vad.onnx": true, "whisper:large-v3-turbo": true },
  recent_activity: [],
};

const MOCK_SETTINGS: SettingsResponse = {
  environment: "development",
  log_level: "INFO",
  restart_required_for_voice: false,
  voice: {
    input_device: null,
    wake_word_engine: "stt",
    wake_word_model: "hey_infinity",
    wake_phrases: ["hey infinity", "infinity"],
    wake_word_threshold: 0.5,
    wake_chime_enabled: true,
    vad_threshold: 0.45,
    speech_start_ms: 160,
    silence_end_ms: 750,
    no_speech_timeout_s: 5.0,
    max_utterance_s: 15.0,
    stt_model: "auto",
    stt_device: "auto",
    stt_compute_type: "auto",
    stt_language: "en",
    audio_normalize: true,
    tts_engine: "piper",
    piper_voice: "en_GB-alan-medium",
  },
  desktop: {
    theme: "dark",
    auto_start_voice: false,
    minimize_to_tray: true,
    notifications_enabled: true,
  },
  sync: {
    enabled: false,
    supabase_url: "",
    supabase_anon_key: "",
    auto_sync_interval_s: 120,
  },
  ai: {
    enabled: false,
    model: "gemini-3.6-flash",
    confirmation_mode: "destructive",
    max_plan_steps: 6,
    timeout_s: 20,
    temperature: 0.1,
    privacy_notice_acknowledged: false,
  },
  monitoring: {
    consent_granted: false,
    enabled: true,
    track_window_titles: false,
    idle_threshold_s: 300,
    min_session_s: 2,
    browser_extension_enabled: true,
    browser_extension_id: "",
    retention_days: 90,
  },
};

describe("Infinity desktop UI", () => {
  beforeEach(() => {
    useAppStore.setState({
      activeSection: "home",
      connectionStatus: "connected",
      connectionError: null,
      wsConnected: true,
      client: null,
      status: MOCK_STATUS,
      voice: MOCK_STATUS.voice,
      settings: MOCK_SETTINGS,
      apps: [
        {
          name: "Notepad",
          aliases: ["notepad"],
          category: "productive",
          launch_type: "exe",
          automation_allowed: true,
        },
      ],
      devices: [],
      tasks: [],
      taskSummary: null,
      syncStatus: null,
      aiStatus: null,
      aiModels: [],
      pendingConfirmations: [],
      monitoringStatus: null,
      activitySummary: null,
      activitySessions: [],
      activityRules: [],
      extensionRegistration: null,
      activity: [],
      liveTranscripts: [],
      notice: null,
      initialize: vi.fn().mockResolvedValue(undefined),
    });
  });

  it("renders Workspace, Voice Assistant, and Settings navigation", async () => {
    const user = userEvent.setup();
    render(<App />);

    expect(screen.getByText("Workspace")).toBeInTheDocument();
    expect(screen.getByText("Standby")).toBeInTheDocument();
    expect(screen.getByText("Notepad")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Voice Assistant" }));
    expect(screen.getByText("Standby (microphone inactive)")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Settings" }));
    expect(screen.getByText("Microphone & Calibration")).toBeInTheDocument();
  });

  it("updates voice state cleanly from WebSocket events", () => {
    useAppStore.getState().handleWsMessage({
      type: "voice.state_changed",
      data: { previous: "standby", state: "idle" },
    });
    expect(useAppStore.getState().voice?.state).toBe("idle");
    expect(useAppStore.getState().voice?.running).toBe(true);
  });

  it("sends Bearer Authorization header on API requests", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => MOCK_STATUS,
    });
    vi.stubGlobal("fetch", fetchMock);

    const api = new InfinityApiClient({
      base_url: "http://127.0.0.1:51234",
      ws_url: "ws://127.0.0.1:51234/api/v1/events",
      token: "secret-token-123",
      port: 51234,
    });
    await api.getStatus();

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:51234/api/v1/status",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer secret-token-123",
        }),
      }),
    );
    vi.unstubAllGlobals();
  });
});
