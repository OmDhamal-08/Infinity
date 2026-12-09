import {
  CheckCircle2,
  Circle,
  Clock,
  Pencil,
  Plus,
  Repeat,
  Search,
  Trash2,
} from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { useAppStore } from "@/stores/appStore";
import type {
  TaskCategory,
  TaskItem,
  TaskPriority,
  TaskRecurrence,
  TaskStatus,
} from "@/types/api";

const PRIORITIES: TaskPriority[] = ["low", "medium", "high", "urgent"];
const CATEGORIES: TaskCategory[] = ["work", "study", "coding", "personal", "health", "other"];

function priorityTone(priority: TaskPriority): "neutral" | "accent" | "warn" | "error" {
  if (priority === "urgent") return "error";
  if (priority === "high") return "warn";
  if (priority === "medium") return "accent";
  return "neutral";
}

function statusLabel(status: TaskStatus): string {
  if (status === "in_progress") return "In Progress";
  if (status === "done") return "Done";
  return "To Do";
}

function toDatetimeLocalValue(iso: string | null): string {
  if (!iso) return "";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function TasksPage() {
  const {
    tasks,
    taskSummary,
    tasksLoading,
    createTask,
    updateTask,
    completeTask,
    reopenTask,
    deleteTask,
  } = useAppStore();

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [category, setCategory] = useState<TaskCategory>("work");
  const [recurrence, setRecurrence] = useState<TaskRecurrence>("none");
  const [dueLocal, setDueLocal] = useState("");
  const [estimatedMinutes, setEstimatedMinutes] = useState("");
  const [showMoreFields, setShowMoreFields] = useState(false);

  const [statusFilter, setStatusFilter] = useState<"all" | TaskStatus>("all");
  const [priorityFilter, setPriorityFilter] = useState<"all" | TaskPriority>("all");
  const [categoryFilter, setCategoryFilter] = useState<"all" | TaskCategory>("all");
  const [recurrenceFilter, setRecurrenceFilter] = useState<"all" | TaskRecurrence>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const [editingTask, setEditingTask] = useState<TaskItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editStatus, setEditStatus] = useState<TaskStatus>("todo");
  const [editPriority, setEditPriority] = useState<TaskPriority>("medium");
  const [editCategory, setEditCategory] = useState<TaskCategory>("work");
  const [editRecurrence, setEditRecurrence] = useState<TaskRecurrence>("none");
  const [editDueLocal, setEditDueLocal] = useState("");
  const [editEstimate, setEditEstimate] = useState("");

  const filteredTasks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return tasks.filter((t) => {
      if (statusFilter !== "all" && t.status !== statusFilter) return false;
      if (priorityFilter !== "all" && t.priority !== priorityFilter) return false;
      if (categoryFilter !== "all" && t.category !== categoryFilter) return false;
      if (recurrenceFilter !== "all" && t.recurrence !== recurrenceFilter) return false;
      if (q && !t.title.toLowerCase().includes(q) && !t.description.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [tasks, statusFilter, priorityFilter, categoryFilter, recurrenceFilter, searchQuery]);

  const handleAdd = async (event: FormEvent) => {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle) return;
    const est = estimatedMinutes.trim() ? Number(estimatedMinutes) : null;
    await createTask({
      title: cleanTitle,
      description: description.trim(),
      priority,
      category,
      recurrence,
      due_at: dueLocal ? new Date(dueLocal).toISOString() : null,
      estimated_minutes: est && est > 0 ? est : null,
    });
    setTitle("");
    setDescription("");
    setRecurrence("none");
    setDueLocal("");
    setEstimatedMinutes("");
  };

  const startEdit = (task: TaskItem) => {
    setEditingTask(task);
    setEditTitle(task.title);
    setEditDescription(task.description);
    setEditStatus(task.status);
    setEditPriority(task.priority);
    setEditCategory(task.category);
    setEditRecurrence(task.recurrence);
    setEditDueLocal(toDatetimeLocalValue(task.due_at));
    setEditEstimate(task.estimated_minutes !== null ? String(task.estimated_minutes) : "");
  };

  const handleSaveEdit = async (event: FormEvent) => {
    event.preventDefault();
    if (!editingTask || !editTitle.trim()) return;
    const parsedEst = editEstimate.trim() ? Number(editEstimate) : null;
    await updateTask(editingTask.id, {
      title: editTitle.trim(),
      description: editDescription.trim(),
      status: editStatus,
      priority: editPriority,
      category: editCategory,
      recurrence: editRecurrence,
      due_at: editDueLocal ? new Date(editDueLocal).toISOString() : null,
      clear_due_at: !editDueLocal && editingTask.due_at !== null,
      estimated_minutes: parsedEst && parsedEst > 0 ? parsedEst : null,
      clear_estimated_minutes: !editEstimate.trim() && editingTask.estimated_minutes !== null,
    });
    setEditingTask(null);
  };

  const nowMs = Date.now();
  const completionPct = taskSummary?.completion_pct ?? 0;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
            Tasks
          </h1>
          <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
            Local SQLite task list with voice commands and optional Supabase sync.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <Badge tone="neutral">{taskSummary?.pending ?? 0} pending</Badge>
          <Badge tone="ok">{completionPct}% complete</Badge>
          {(taskSummary?.overdue ?? 0) > 0 && (
            <Badge tone="error">{taskSummary?.overdue} overdue</Badge>
          )}
        </div>
      </div>

      {/* Add Task Form */}
      <Card>
        <CardHeader>
          <CardTitle>New Task</CardTitle>
          <button
            type="button"
            onClick={() => setShowMoreFields((prev) => !prev)}
            className="text-xs font-medium text-[var(--accent)] hover:underline cursor-pointer"
          >
            {showMoreFields ? "Hide details" : "Details & deadline"}
          </button>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleAdd(e)} className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Add a task (e.g. Finish system design notes)..."
                aria-label="Task title"
                className="h-9 min-w-[240px] flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none"
              />

              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as TaskPriority)}
                aria-label="New task priority"
                className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    Priority: {p}
                  </option>
                ))}
              </select>

              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as TaskCategory)}
                aria-label="New task category"
                className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    Category: {c}
                  </option>
                ))}
              </select>

              <select
                value={recurrence}
                onChange={(e) => setRecurrence(e.target.value as TaskRecurrence)}
                aria-label="New task repeat"
                className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
              >
                <option value="none">Repeat: Once</option>
                <option value="daily">Repeat: Daily</option>
              </select>

              <Button type="submit" variant="primary">
                <Plus className="h-4 w-4" />
                Add Task
              </Button>
            </div>

            {showMoreFields && (
              <div className="grid grid-cols-1 gap-3 border-t border-[var(--border-subtle)] pt-3 sm:grid-cols-3">
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optional notes..."
                  aria-label="Task notes"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] sm:col-span-1"
                />
                <input
                  type="datetime-local"
                  value={dueLocal}
                  onChange={(e) => setDueLocal(e.target.value)}
                  aria-label="Due date"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                />
                <input
                  type="number"
                  min={1}
                  max={1440}
                  value={estimatedMinutes}
                  onChange={(e) => setEstimatedMinutes(e.target.value)}
                  placeholder="Est. minutes (optional)"
                  aria-label="Estimated minutes"
                  className="h-9 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
                />
              </div>
            )}
          </form>
        </CardContent>
      </Card>

      {/* Filters & Task List */}
      <Card>
        <CardHeader className="flex-wrap gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ["all", "All"],
                ["todo", "To Do"],
                ["in_progress", "In Progress"],
                ["done", "Done"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setStatusFilter(key)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                  statusFilter === key
                    ? "bg-[var(--bg-elevated)] text-[var(--text-primary)] border border-[var(--border-strong)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search tasks..."
                aria-label="Search tasks"
                className="h-8 w-44 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] pl-8 pr-2.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
              />
            </div>

            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value as "all" | TaskPriority)}
              aria-label="Filter by priority"
              className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
            >
              <option value="all">All priorities</option>
              {PRIORITIES.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>

            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as "all" | TaskCategory)}
              aria-label="Filter by category"
              className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
            >
              <option value="all">All categories</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>

            <select
              value={recurrenceFilter}
              onChange={(e) => setRecurrenceFilter(e.target.value as "all" | TaskRecurrence)}
              aria-label="Filter by repeat"
              className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
            >
              <option value="all">All schedules</option>
              <option value="daily">Daily</option>
              <option value="none">One-time</option>
            </select>
          </div>
        </CardHeader>

        <CardContent className="p-0">
          {tasksLoading && tasks.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-[var(--text-muted)]">
              Loading tasks...
            </div>
          ) : filteredTasks.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-[var(--text-muted)]">
              {tasks.length === 0
                ? 'No tasks yet. Add one above or say "add task prepare demo".'
                : "No tasks match the selected filters."}
            </div>
          ) : (
            <ul className="divide-y divide-[var(--border-subtle)]">
              {filteredTasks.map((task) => {
                const isOverdue =
                  task.status !== "done" &&
                  task.due_at !== null &&
                  new Date(task.due_at).getTime() < nowMs;
                const isEditing = editingTask?.id === task.id;

                return (
                  <li key={task.id} className="px-4 py-3">
                    {isEditing ? (
                      <form onSubmit={(e) => void handleSaveEdit(e)} className="space-y-2.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <input
                            type="text"
                            value={editTitle}
                            onChange={(e) => setEditTitle(e.target.value)}
                            aria-label="Edit task title"
                            className="h-8 min-w-[220px] flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-sm text-[var(--text-primary)]"
                          />
                          <select
                            value={editStatus}
                            onChange={(e) => setEditStatus(e.target.value as TaskStatus)}
                            aria-label="Edit task status"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          >
                            <option value="todo">To Do</option>
                            <option value="in_progress">In Progress</option>
                            <option value="done">Done</option>
                          </select>
                          <select
                            value={editPriority}
                            onChange={(e) => setEditPriority(e.target.value as TaskPriority)}
                            aria-label="Edit task priority"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          >
                            {PRIORITIES.map((p) => (
                              <option key={p} value={p}>
                                {p}
                              </option>
                            ))}
                          </select>
                          <select
                            value={editCategory}
                            onChange={(e) => setEditCategory(e.target.value as TaskCategory)}
                            aria-label="Edit task category"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          >
                            {CATEGORIES.map((c) => (
                              <option key={c} value={c}>
                                {c}
                              </option>
                            ))}
                          </select>
                          <select
                            value={editRecurrence}
                            onChange={(e) => setEditRecurrence(e.target.value as TaskRecurrence)}
                            aria-label="Edit task repeat"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          >
                            <option value="none">Once</option>
                            <option value="daily">Daily</option>
                          </select>
                        </div>

                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                          <input
                            type="text"
                            value={editDescription}
                            onChange={(e) => setEditDescription(e.target.value)}
                            placeholder="Notes..."
                            aria-label="Edit task notes"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                          />
                          <input
                            type="datetime-local"
                            value={editDueLocal}
                            onChange={(e) => setEditDueLocal(e.target.value)}
                            aria-label="Edit due date"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          />
                          <input
                            type="number"
                            min={1}
                            max={1440}
                            value={editEstimate}
                            onChange={(e) => setEditEstimate(e.target.value)}
                            placeholder="Est. mins"
                            aria-label="Edit estimated minutes"
                            className="h-8 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 text-xs text-[var(--text-primary)]"
                          />
                        </div>

                        <div className="flex items-center gap-2">
                          <Button type="submit" variant="primary" size="sm">
                            Save
                          </Button>
                          <Button
                            type="button"
                            variant="secondary"
                            size="sm"
                            onClick={() => setEditingTask(null)}
                          >
                            Cancel
                          </Button>
                        </div>
                      </form>
                    ) : (
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="flex min-w-0 flex-1 items-start gap-2.5">
                          <button
                            type="button"
                            onClick={() =>
                              void (task.status === "done"
                                ? reopenTask(task.id)
                                : completeTask(task.id))
                            }
                            aria-label={
                              task.status === "done"
                                ? `Reopen ${task.title}`
                                : `Complete ${task.title}`
                            }
                            className="mt-0.5 text-[var(--text-muted)] hover:text-[var(--accent)] cursor-pointer"
                          >
                            {task.status === "done" ? (
                              <CheckCircle2 className="h-4 w-4 text-[var(--status-ok)]" />
                            ) : (
                              <Circle className="h-4 w-4" />
                            )}
                          </button>

                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`text-sm font-medium ${
                                  task.status === "done"
                                    ? "line-through text-[var(--text-muted)]"
                                    : "text-[var(--text-primary)]"
                                }`}
                              >
                                {task.title}
                              </span>
                              <Badge tone={priorityTone(task.priority)}>{task.priority}</Badge>
                              <Badge tone="neutral">{task.category}</Badge>
                              {task.recurrence === "daily" && (
                                <Badge tone="accent">
                                  <Repeat className="h-3 w-3" />
                                  Daily
                                </Badge>
                              )}
                              {isOverdue && <Badge tone="error">Overdue</Badge>}
                            </div>

                            {task.description && (
                              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                                {task.description}
                              </p>
                            )}

                            <div className="mt-1 flex flex-wrap items-center gap-3 text-[11px] text-[var(--text-muted)]">
                              <span>{statusLabel(task.status)}</span>
                              {task.due_at && (
                                <span>Due {new Date(task.due_at).toLocaleString()}</span>
                              )}
                              {task.estimated_minutes !== null && (
                                <span className="inline-flex items-center gap-1">
                                  <Clock className="h-3 w-3" />
                                  {task.estimated_minutes}m
                                </span>
                              )}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5">
                          <select
                            value={task.status}
                            onChange={(e) =>
                              void updateTask(task.id, {
                                status: e.target.value as TaskStatus,
                              })
                            }
                            aria-label={`Status for ${task.title}`}
                            className="h-7 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 text-xs text-[var(--text-primary)]"
                          >
                            <option value="todo">To Do</option>
                            <option value="in_progress">In Progress</option>
                            <option value="done">Done</option>
                          </select>

                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label={`Edit ${task.title}`}
                            onClick={() => startEdit(task)}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>

                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label={`Delete ${task.title}`}
                            onClick={() => void deleteTask(task.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
