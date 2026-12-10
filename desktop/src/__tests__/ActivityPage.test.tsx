import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ActivityPage } from "@/pages/ActivityPage";
import { useAppStore } from "@/stores/appStore";

describe("ActivityPage", () => {
  beforeEach(() => {
    useAppStore.setState({
      settings: null,
      monitoringStatus: {
        consent_granted: false,
        enabled: true,
        active: false,
        paused: false,
        paused_until: null,
        is_idle: false,
        idle_seconds: 0,
        current_app: null,
        current_app_category: null,
        current_domain: null,
        current_domain_category: null,
        extension_connected: false,
        extension_last_seen: null,
        native_host_registered: false,
        track_window_titles: false,
        idle_threshold_s: 300,
      },
      activitySummary: {
        date: "2026-12-10",
        total_active_seconds: 0,
        productive_seconds: 0,
        learning_seconds: 0,
        entertainment_seconds: 0,
        neutral_seconds: 0,
        break_seconds: 0,
        unknown_seconds: 0,
        manual_entries_count: 0,
        top_apps: [],
        top_domains: [],
      },
      activitySessions: [],
      activityRules: [],
      extensionRegistration: null,
      selectedActivityDate: "2026-12-10",
      monitoringLoading: false,
      refreshMonitoring: vi.fn().mockResolvedValue(undefined),
      grantMonitoringConsent: vi.fn().mockResolvedValue(undefined),
      pauseMonitoring: vi.fn().mockResolvedValue(undefined),
      resumeMonitoring: vi.fn().mockResolvedValue(undefined),
      logManualActivity: vi.fn().mockResolvedValue(undefined),
      deleteActivitySession: vi.fn().mockResolvedValue(undefined),
      saveActivityRule: vi.fn().mockResolvedValue(undefined),
      registerBrowserExtension: vi.fn().mockResolvedValue(undefined),
    });
  });

  it("shows explicit consent gate before monitoring is enabled", async () => {
    const grantMonitoringConsent = vi.fn().mockResolvedValue(undefined);
    useAppStore.setState({ grantMonitoringConsent });
    const user = userEvent.setup();

    render(<ActivityPage />);

    expect(screen.getByText("Monitoring Consent & Privacy Scope")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enable Activity Monitoring" }));
    expect(grantMonitoringConsent).toHaveBeenCalledTimes(1);
  });

  it("renders summary, pause controls, manual logging, and category overrides when consented", async () => {
    const pauseMonitoring = vi.fn().mockResolvedValue(undefined);
    const logManualActivity = vi.fn().mockResolvedValue(undefined);
    const saveActivityRule = vi.fn().mockResolvedValue(undefined);
    useAppStore.setState({
      pauseMonitoring,
      logManualActivity,
      saveActivityRule,
      monitoringStatus: {
        consent_granted: true,
        enabled: true,
        active: true,
        paused: false,
        paused_until: null,
        is_idle: false,
        idle_seconds: 0,
        current_app: "VS Code",
        current_app_category: "productive",
        current_domain: "github.com",
        current_domain_category: "productive",
        extension_connected: true,
        extension_last_seen: "2026-12-10T10:00:00Z",
        native_host_registered: true,
        track_window_titles: false,
        idle_threshold_s: 300,
      },
      activitySummary: {
        date: "2026-12-10",
        total_active_seconds: 3600,
        productive_seconds: 2400,
        learning_seconds: 1200,
        entertainment_seconds: 0,
        neutral_seconds: 0,
        break_seconds: 0,
        unknown_seconds: 0,
        manual_entries_count: 0,
        top_apps: [
          { subject: "VS Code", identifier: "code.exe", category: "productive", seconds: 2400 },
        ],
        top_domains: [
          { subject: "github.com", identifier: "github.com", category: "productive", seconds: 1200 },
        ],
      },
      activitySessions: [
        {
          id: "sess-1",
          kind: "website",
          subject: "youtube.com",
          identifier: "youtube.com",
          category: "entertainment",
          browser: "chrome",
          window_title: null,
          notes: "",
          started_at: "2026-12-10T09:00:00Z",
          ended_at: "2026-12-10T09:20:00Z",
          duration_seconds: 1200,
          created_at: "2026-12-10T09:20:00Z",
        },
      ],
    });

    const user = userEvent.setup();
    render(<ActivityPage />);

    expect(screen.getAllByText("VS Code").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("github.com").length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole("button", { name: "Pause 30m" }));
    expect(pauseMonitoring).toHaveBeenCalledWith(30);

    await user.type(screen.getByLabelText("Manual activity title"), "Reading Algorithms");
    await user.click(screen.getByRole("button", { name: "Log" }));
    expect(logManualActivity).toHaveBeenCalledWith({
      title: "Reading Algorithms",
      category: "learning",
      duration_minutes: 30,
      notes: "",
    });

    await user.selectOptions(screen.getByLabelText("Category for youtube.com"), "learning");
    expect(saveActivityRule).toHaveBeenCalledWith({
      kind: "domain",
      pattern: "youtube.com",
      category: "learning",
      reclassify_existing: true,
    });
  });

  it("handles monitoring.status_changed WebSocket updates", () => {
    useAppStore.getState().handleWsMessage({
      type: "monitoring.status_changed",
      data: {
        consent_granted: true,
        enabled: false,
        active: false,
        paused: true,
        paused_until: null,
        is_idle: false,
        idle_seconds: 0,
        current_app: null,
        current_app_category: null,
        current_domain: null,
        current_domain_category: null,
        extension_connected: false,
        extension_last_seen: null,
        native_host_registered: false,
        track_window_titles: false,
        idle_threshold_s: 300,
      },
    });
    expect(useAppStore.getState().monitoringStatus?.paused).toBe(true);
  });
});
