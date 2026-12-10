import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { HomePage } from "@/pages/HomePage";
import { SettingsPage } from "@/pages/SettingsPage";
import { useAppStore } from "@/stores/appStore";
import type { AIStatus, SettingsResponse } from "@/types/api";

const BASE_SETTINGS: SettingsResponse = {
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

const BASE_AI_STATUS: AIStatus = {
  enabled: false,
  available: false,
  model: "gemini-3.6-flash",
  api_key_configured: false,
  confirmation_mode: "destructive",
  privacy_notice_acknowledged: false,
  pending_confirmations: [],
  last_error: null,
};

describe("Phase 5 AI Settings and Confirmation UI", () => {
  beforeEach(() => {
    useAppStore.setState({
      settings: BASE_SETTINGS,
      aiStatus: BASE_AI_STATUS,
      aiModels: [],
      aiModelsBusy: false,
      pendingConfirmations: [],
      aiBusy: false,
      apps: [],
      tasks: [],
      taskSummary: null,
      activity: [],
      devices: [],
      status: null,
      voice: null,
    });
  });

  it("renders AI Assistant tab with privacy notice and key form", async () => {
    const saveAiKey = vi.fn().mockResolvedValue(undefined);
    useAppStore.setState({ saveAiKey });
    const user = userEvent.setup();
    render(<SettingsPage />);

    await user.click(screen.getByRole("button", { name: "AI Assistant" }));
    expect(screen.getByText("Privacy & Free-Tier Notice")).toBeInTheDocument();
    expect(screen.getByText("Not configured")).toBeInTheDocument();

    const labelInput = screen.getByLabelText("Gemini API key label");
    const input = screen.getByLabelText("Gemini API key");
    await user.type(labelInput, "Project 2");
    await user.type(input, "AIzaSyTestKey123456");
    await user.click(screen.getByRole("button", { name: "Add & Use Key" }));

    expect(saveAiKey).toHaveBeenCalledWith("AIzaSyTestKey123456", "Project 2");
  });

  it("allows setting a custom Gemini model ID", async () => {
    const saveSettings = vi.fn().mockResolvedValue(undefined);
    useAppStore.setState({ saveSettings });
    const user = userEvent.setup();
    render(<SettingsPage />);

    await user.click(screen.getByRole("button", { name: "AI Assistant" }));
    const customInput = screen.getByLabelText("Custom Gemini model ID");
    await user.clear(customInput);
    await user.type(customInput, "gemini-3.8-flash");
    await user.click(screen.getByRole("button", { name: "Set Model ID" }));

    expect(saveSettings).toHaveBeenCalledWith({ ai: { model: "gemini-3.8-flash" } });
  });

  it("renders pending confirmation banner and dispatches Approve and Cancel", async () => {
    const approveAiConfirmation = vi.fn().mockResolvedValue(undefined);
    const rejectAiConfirmation = vi.fn().mockResolvedValue(undefined);
    useAppStore.setState({
      approveAiConfirmation,
      rejectAiConfirmation,
      pendingConfirmations: [
        {
          id: "conf-1",
          created_at: "2026-12-09T12:00:00Z",
          expires_at: "2026-12-09T12:03:00Z",
          original_prompt: "remove my draft task",
          summary: "delete_task",
          current_step_index: 0,
          steps: [
            {
              step_index: 0,
              tool_name: "delete_task",
              arguments: { task: "draft" },
              rationale: "Delete draft task",
              requires_confirmation: true,
            },
          ],
        },
      ],
    });

    const user = userEvent.setup();
    render(<HomePage />);

    expect(screen.getByText("Confirmation Required")).toBeInTheDocument();
    expect(screen.getByText(/delete_task/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Approve" }));
    expect(approveAiConfirmation).toHaveBeenCalledWith("conf-1");

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(rejectAiConfirmation).toHaveBeenCalledWith("conf-1");
  });
});
