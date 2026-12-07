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
  ActivityItem,
  AppInfo,
  AudioDeviceInfo,
  LiveTranscript,
  MicTestResponse,
  SettingsPatchRequest,
  SettingsResponse,
  StatusResponse,
  VoiceLifecycleStatus,
  VoiceStateResponse,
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
  notice: { kind: "info" | "success" | "error"; text: string } | null;

  setActiveSection: (section: NavSection) => void;
  clearNotice: () => void;
  initialize: () => Promise<void>;
  refreshStatus: () => Promise<void>;
  refreshDevices: () => Promise<void>;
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
  notice: null,

  setActiveSection: (section) => set({ activeSection: section }),
  clearNotice: () => set({ notice: null }),

  initialize: async () => {
    set({ connectionStatus: "connecting", connectionError: null });
    try {
      const conn = await getBackendConnection();
      const client = new InfinityApiClient(conn);
      const [status, settings, apps, devices, autostartEnabled] = await Promise.all([
        client.getStatus(),
        client.getSettings(),
        client.getApps(),
        client.getAudioDevices().catch(() => [] as AudioDeviceInfo[]),
        getAutostartEnabled().catch(() => false),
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
      set({
        settings: updated,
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

  handleWsMessage: (envelope) => {
    const data = envelope.data ?? {};
    if (envelope.type === "auth.ok") {
      const voice = data.voice as VoiceStateResponse | undefined;
      const recent = data.recent_activity as ActivityItem[] | undefined;
      set((state) => ({
        voice: voice ?? state.voice,
        activity: recent ?? state.activity,
      }));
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
    }
  },
}));
