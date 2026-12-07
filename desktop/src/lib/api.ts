import type {
  AppInfo,
  AudioDeviceInfo,
  BackendConnection,
  CommandResponse,
  MicTestResponse,
  ModelDownloadResponse,
  ModelsStatusResponse,
  SettingsPatchRequest,
  SettingsResponse,
  StatusResponse,
  VoiceActionResponse,
  VoiceStateResponse,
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
}
