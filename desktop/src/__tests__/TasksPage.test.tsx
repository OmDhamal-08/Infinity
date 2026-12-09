import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TasksPage } from "@/pages/TasksPage";
import { useAppStore } from "@/stores/appStore";
import type { TaskItem, TaskSummary } from "@/types/api";

const SAMPLE_TASKS: TaskItem[] = [
  {
    id: "t-1",
    title: "Finish Phase 4 SQLite schema",
    description: "Verify Alembic migrations and WAL mode",
    status: "todo",
    priority: "high",
    category: "coding",
    recurrence: "none",
    recurrence_date: null,
    due_at: null,
    estimated_minutes: 45,
    completed_at: null,
    created_at: "2026-12-08T10:00:00Z",
    updated_at: "2026-12-08T10:00:00Z",
    deleted_at: null,
    sync_version: 1,
  },
  {
    id: "t-2",
    title: "Draft walkthrough notes",
    description: "",
    status: "done",
    priority: "low",
    category: "work",
    recurrence: "daily",
    recurrence_date: "2026-12-08",
    due_at: null,
    estimated_minutes: 15,
    completed_at: "2026-12-08T11:00:00Z",
    created_at: "2026-12-08T09:00:00Z",
    updated_at: "2026-12-08T11:00:00Z",
    deleted_at: null,
    sync_version: 2,
  },
];

const SAMPLE_SUMMARY: TaskSummary = {
  total: 2,
  todo: 1,
  in_progress: 0,
  completed: 1,
  pending: 1,
  overdue: 0,
  completion_pct: 50.0,
  by_priority: { low: 0, medium: 0, high: 1, urgent: 0 },
};

describe("TasksPage", () => {
  const createTask = vi.fn().mockResolvedValue(undefined);
  const updateTask = vi.fn().mockResolvedValue(undefined);
  const completeTask = vi.fn().mockResolvedValue(undefined);
  const reopenTask = vi.fn().mockResolvedValue(undefined);
  const deleteTask = vi.fn().mockResolvedValue(undefined);

  beforeEach(() => {
    vi.clearAllMocks();
    useAppStore.setState({
      tasks: SAMPLE_TASKS,
      taskSummary: SAMPLE_SUMMARY,
      tasksLoading: false,
      createTask,
      updateTask,
      completeTask,
      reopenTask,
      deleteTask,
    });
  });

  it("renders tasks summary, filters, and supports creating/completing/deleting tasks", async () => {
    const user = userEvent.setup();
    render(<TasksPage />);

    expect(screen.getByText("1 pending")).toBeInTheDocument();
    expect(screen.getByText("50% complete")).toBeInTheDocument();
    expect(screen.getByText("Finish Phase 4 SQLite schema")).toBeInTheDocument();
    expect(screen.getByText("Daily", { selector: "span" })).toBeInTheDocument();

    const titleInput = screen.getByLabelText("Task title");
    await user.type(titleInput, "Review PR checks");
    await user.selectOptions(screen.getByLabelText("New task repeat"), "daily");
    await user.click(screen.getByRole("button", { name: "Add Task" }));

    expect(createTask).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Review PR checks",
        priority: "medium",
        category: "work",
        recurrence: "daily",
      }),
    );

    await user.click(screen.getByLabelText("Complete Finish Phase 4 SQLite schema"));
    expect(completeTask).toHaveBeenCalledWith("t-1");

    await user.click(screen.getByLabelText("Delete Draft walkthrough notes"));
    expect(deleteTask).toHaveBeenCalledWith("t-2");

    await user.selectOptions(screen.getByLabelText("Filter by repeat"), "daily");
    expect(screen.queryByText("Finish Phase 4 SQLite schema")).not.toBeInTheDocument();
    expect(screen.getByText("Draft walkthrough notes")).toBeInTheDocument();
  });
});
