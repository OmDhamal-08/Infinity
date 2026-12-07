import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AutomationPage } from "@/pages/AutomationPage";
import { useAppStore } from "@/stores/appStore";

describe("AutomationPage", () => {
  const executeWorkflow = vi.fn().mockResolvedValue(undefined);
  const scanInstalledApps = vi.fn().mockResolvedValue(undefined);
  const installPlacementTemplate = vi.fn().mockResolvedValue(undefined);
  const launchBrowserProfile = vi.fn().mockResolvedValue(undefined);

  beforeEach(() => {
    vi.clearAllMocks();
    useAppStore.setState({
      apps: [
        {
          name: "Notepad",
          aliases: ["notepad"],
          category: "neutral",
          launch_type: "exe",
          target: "notepad.exe",
          automation_allowed: true,
          source: "default",
          is_override: false,
        },
      ],
      discoveredApps: [],
      discoverBusy: false,
      browserProfiles: [
        {
          browser: "chrome",
          directory: "Profile 1",
          display_name: "Professional Email",
          email: "student@college.edu",
        },
      ],
      gmailShortcuts: [
        {
          id: "college-gmail",
          name: "College Gmail",
          aliases: ["college"],
          browser: "chrome",
          profile_directory: "Profile 1",
          account_index: 1,
        },
      ],
      websiteBookmarks: [
        {
          id: "leetcode",
          name: "LeetCode",
          aliases: ["dsa"],
          url: "https://leetcode.com",
          browser: "chrome",
          profile_directory: "Profile 1",
        },
      ],
      folderBookmarks: [],
      workflows: [
        {
          id: "placement-workspace",
          name: "Placement Workspace",
          aliases: ["placement"],
          description: "Opens VS Code, Chrome portals, Gmail, and Documents.",
          stop_on_error: false,
          steps: [
            { type: "open_app", app_name: "VS Code", label: "Launch VS Code" },
            { type: "open_folder", path: "Documents", label: "Open Documents" },
          ],
        },
      ],
      workflowRunningId: null,
      liveWorkflowSteps: [],
      lastWorkflowRun: null,
      executeWorkflow,
      scanInstalledApps,
      installPlacementTemplate,
      launchBrowserProfile,
    });
  });

  it("renders saved workflows and triggers execution + template creation", async () => {
    const user = userEvent.setup();
    render(<AutomationPage />);

    expect(screen.getByText("Placement Workspace")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Run" }));
    expect(executeWorkflow).toHaveBeenCalledWith("placement-workspace");

    await user.click(screen.getByRole("button", { name: "Create Placement Workspace" }));
    expect(installPlacementTemplate).toHaveBeenCalled();
  });

  it("switches to App Registry and Profiles/Websites/Gmail tabs with live profile launch", async () => {
    const user = userEvent.setup();
    render(<AutomationPage />);

    await user.click(screen.getByRole("button", { name: /App Registry/i }));
    expect(screen.getByText("Notepad")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Scan Installed Windows Apps/i }));
    expect(scanInstalledApps).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /Profiles, Gmail, Websites & Folders/i }));
    expect(screen.getByText("College Gmail")).toBeInTheDocument();
    expect(screen.getByText("LeetCode")).toBeInTheDocument();
    expect(screen.getByText("student@college.edu")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Open Gmail/i }));
    expect(launchBrowserProfile).toHaveBeenCalledWith({
      browser: "chrome",
      profile_directory: "Profile 1",
      open_gmail: true,
      account_index: 0,
    });
  });
});
