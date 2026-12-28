import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage, openEventStream } from "../lib/api";
import { ACTIVE_STATES, TERMINAL_STATES, agentApi } from "../lib/agent";
import type { ActivityEvent, AgentTask } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";
import { EmptyState, ErrorState, LoadingBlock, StatusBadge, formatTime } from "../components/states";
import { ApprovalCard } from "../components/ApprovalCard";
import { TaskPlan } from "../components/TaskPlan";
import { ActivityTimeline } from "../components/ActivityTimeline";

export function AgentPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [tasks, setTasks] = useState<AgentTask[]>([]);
  const [tasksLoading, setTasksLoading] = useState(true);
  const [tasksError, setTasksError] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [activeTask, setActiveTask] = useState<AgentTask | null>(null);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  const [prompt, setPrompt] = useState("");
  const [creating, setCreating] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [providerHint, setProviderHint] = useState<"unknown" | "ready" | "missing">("unknown");
  const streamAbort = useRef<AbortController | null>(null);

  const loadTasks = useCallback(
    async (selectId?: string | null) => {
      setTasksLoading(true);
      try {
        const data = await agentApi.list(currentProjectId);
        setTasks(data.tasks);
        setTasksError(null);
        setActiveId((prev) => {
          const wanted = selectId ?? prev;
          if (wanted && data.tasks.some((task) => task.id === wanted)) return wanted;
          return data.tasks[0]?.id ?? null;
        });
      } catch (err) {
        setTasksError(errorMessage(err));
      } finally {
        setTasksLoading(false);
      }
    },
    [currentProjectId],
  );

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  useEffect(() => {
    let cancelled = false;
    api
      .get<{ defaults: { provider_profile_id: string; model: string }; profiles: unknown[] }>("/api/providers")
      .then((data) => {
        if (cancelled) return;
        setProviderHint(data.defaults?.provider_profile_id && data.defaults?.model ? "ready" : "missing");
      })
      .catch(() => {
        if (!cancelled) setProviderHint("unknown");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const refreshActive = useCallback(async (id: string) => {
    try {
      const task = await agentApi.get(id);
      setActiveTask((prev) => (prev && prev.id === id ? task : prev));
      setTasks((prev) => prev.map((item) => (item.id === id ? { ...item, ...task } : item)));
      if (TERMINAL_STATES.has(task.state)) {
        // Refresh the list once on terminal state to keep state badges current.
        void agentApi
          .list(currentProjectId)
          .then((data) => setTasks(data.tasks))
          .catch(() => undefined);
      }
      return task;
    } catch {
      return null;
    }
  }, [currentProjectId]);

  // Load the selected task and open the SSE stream.
  useEffect(() => {
    streamAbort.current?.abort();
    setEvents([]);
    setActiveTask(null);
    if (!activeId) return;
    let cancelled = false;
    let controller: AbortController | null = null;

    void (async () => {
      const task = await agentApi.get(activeId).catch((err) => {
        if (!cancelled) setTasksError(errorMessage(err));
        return null;
      });
      if (cancelled || !task) return;
      setActiveTask(task);
      controller = new AbortController();
      streamAbort.current = controller;
      let refreshTimer: number | null = null;
      const scheduleRefresh = () => {
        if (refreshTimer !== null) return;
        refreshTimer = window.setTimeout(() => {
          refreshTimer = null;
          if (!cancelled) void refreshActive(activeId);
        }, 80);
      };
      try {
        await openEventStream(
          `/api/agent/tasks/${activeId}/events`,
          (ev) => {
            if (ev.event !== "activity") return;
            const event = ev.data as ActivityEvent;
            setEvents((prev) => (prev.some((item) => item.id === event.id) ? prev : [...prev, event]));
            scheduleRefresh();
          },
          controller.signal,
        );
      } catch {
        // The poll loop below is the fallback when the stream cannot connect.
      }
    })();

    return () => {
      cancelled = true;
      streamAbort.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, refreshActive]);

  // Poll while the active task is not in a terminal state.
  useEffect(() => {
    if (!activeId) return;
    const state = activeTask?.state;
    if (state && TERMINAL_STATES.has(state)) return;
    const timer = window.setInterval(() => {
      void refreshActive(activeId);
    }, 1200);
    return () => window.clearInterval(timer);
  }, [activeId, activeTask?.state, refreshActive]);

  const activeIsLive = activeTask ? !TERMINAL_STATES.has(activeTask.state) : false;
  const pending = activeTask?.pending_approval ?? null;
  const activeSteps = activeTask?.steps ?? [];

  async function handleCreate() {
    if (!currentProject) {
      toast("Select a project in the top bar first.", "error");
      return;
    }
    if (!prompt.trim()) {
      toast("Enter a task prompt.", "error");
      return;
    }
    setCreating(true);
    try {
      const created = await agentApi.create(currentProject.id, prompt.trim());
      setPrompt("");
      try {
        await agentApi.start(created.id);
      } catch (err) {
        toast(`Task saved as draft, but it could not start: ${errorMessage(err)}`, "error");
      }
      await loadTasks(created.id);
      setActiveId(created.id);
      toast("Task started.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setCreating(false);
    }
  }

  async function runAction(action: string, fn: () => Promise<AgentTask>) {
    if (!activeId) return;
    setBusyAction(action);
    try {
      const updated = await fn();
      setActiveTask(updated);
      setTasks((prev) => prev.map((item) => (item.id === updated.id ? { ...item, ...updated } : item)));
      void refreshActive(activeId);
    } catch (err) {
      toast(errorMessage(err), "error");
      void refreshActive(activeId);
    } finally {
      setBusyAction(null);
    }
  }

  const statusSummary = useMemo(() => {
    if (!activeTask) return "";
    switch (activeTask.state) {
      case "draft":
        return "This task is a draft and has not started.";
      case "planning":
        return "The agent is planning the task.";
      case "running":
        return "The agent is running.";
      case "waiting_approval":
        return "The agent needs your approval to continue.";
      case "paused":
        return "The task is paused. Resume it to continue.";
      case "completed":
        return "The task finished.";
      case "failed":
        return "The task failed.";
      case "cancelled":
        return "The task was cancelled.";
      default:
        return "";
    }
  }, [activeTask]);

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Agent</h1>
          <div className="desc">
            Task-driven research. The agent plans, requests policy-checked tools, stops for your approval, and keeps an
            auditable event trail. Findings are drafts until you confirm them.
          </div>
        </div>
        <div className="actions">
          <Link className="btn" to="/providers">
            Provider settings
          </Link>
        </div>
      </div>

      {providerHint === "missing" ? (
        <div className="banner">
          No default provider and model are configured. <Link to="/providers">Set a default model</Link> before running a task.
        </div>
      ) : null}

      <div className="split">
        <div className="stack">
          <div className="panel">
            <div className="panel-header">
              <span>New task</span>
              <div className="right faint small">
                {currentProject ? `Project: ${currentProject.name}` : "No project selected"}
              </div>
            </div>
            <div className="panel-body">
              <div className="field" style={{ marginBottom: 8 }}>
                <label htmlFor="agent-prompt">Task prompt</label>
                <textarea
                  id="agent-prompt"
                  className="textarea"
                  rows={3}
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  placeholder="Example: Review the login page of app.example.com inside scope, save observations, and draft findings for missing security headers."
                  disabled={creating}
                />
                <span className="hint">
                  The task uses the project's confirmed scope. Out-of-scope or destructive actions are denied by the policy
                  engine outside the model.
                </span>
              </div>
              <div className="row wrap">
                <button className="btn primary" onClick={() => void handleCreate()} disabled={creating || !currentProject || !prompt.trim()}>
                  <Icon name="play" size={12} /> {creating ? "Starting..." : "Create and start task"}
                </button>
                {!currentProject ? <span className="small muted">Select a project in the top bar to start a task.</span> : null}
              </div>
            </div>
          </div>

          {!activeTask ? (
            <div className="panel">
              <EmptyState title="No task selected">
                {tasks.length === 0 ? "Create a task above or select a project with existing tasks." : "Select a task from the list."}
              </EmptyState>
            </div>
          ) : (
            <>
              <div className="panel">
                <div className="panel-header">
                  <span>Active task</span>
                  <div className="right">
                    <StatusBadge status={activeTask.state} />
                    {activeTask.state === "planning" || activeTask.state === "running" ? (
                      <button
                        className="btn sm"
                        onClick={() => void runAction("pause", () => agentApi.pause(activeTask.id))}
                        disabled={busyAction !== null}
                      >
                        <Icon name="pause" size={11} /> Pause
                      </button>
                    ) : null}
                    {activeTask.state === "paused" ? (
                      <button
                        className="btn sm primary"
                        onClick={() => void runAction("resume", () => agentApi.resume(activeTask.id))}
                        disabled={busyAction !== null}
                      >
                        <Icon name="play" size={11} /> Resume
                      </button>
                    ) : null}
                    {activeIsLive ? (
                      <button
                        className="btn sm danger"
                        onClick={() => void runAction("cancel", () => agentApi.cancel(activeTask.id))}
                        disabled={busyAction !== null}
                      >
                        <Icon name="stop" size={11} /> Cancel
                      </button>
                    ) : null}
                  </div>
                </div>
                <div className="panel-body stack" style={{ gap: 10 }}>
                  <div>
                    <h2>{activeTask.title}</h2>
                    <div className="muted small" style={{ marginTop: 3, whiteSpace: "pre-wrap" }}>
                      {activeTask.prompt}
                    </div>
                    <div className="faint small" style={{ marginTop: 4 }}>
                      {statusSummary} · created {formatTime(activeTask.created_at)}
                      {activeTask.finished_at ? ` · finished ${formatTime(activeTask.finished_at)}` : ""}
                    </div>
                  </div>
                  {activeTask.error ? <div className="banner error">{activeTask.error}</div> : null}
                  {pending ? (
                    <ApprovalCard
                      pending={pending}
                      busy={busyAction !== null}
                      onApprove={() =>
                        void runAction("approve", () => agentApi.approve(activeTask.id, pending.step_id))
                      }
                      onReject={() => void runAction("reject", () => agentApi.reject(activeTask.id, pending.step_id))}
                    />
                  ) : null}
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Plan steps</span>
                  <div className="right faint small">{activeSteps.length} steps</div>
                </div>
                <div className="panel-body">
                  {activeSteps.length === 0 && ACTIVE_STATES.has(activeTask.state) ? (
                    <LoadingBlock lines={2} />
                  ) : (
                    <TaskPlan steps={activeSteps} />
                  )}
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Event timeline</span>
                  <div className="right faint small">{events.length} events</div>
                </div>
                <div className="panel-body">
                  <ActivityTimeline events={events} />
                </div>
              </div>
            </>
          )}
        </div>

        <div className="stack">
          <div className="panel">
            <div className="panel-header">
              <span>Tasks</span>
              <div className="right">
                <button className="btn sm ghost icon-btn" onClick={() => void loadTasks()} title="Refresh tasks">
                  <Icon name="refresh" size={13} />
                </button>
              </div>
            </div>
            <div className="panel-body stack" style={{ gap: 6 }}>
              {tasksError ? <ErrorState message={tasksError} onRetry={() => void loadTasks()} /> : null}
              {tasksLoading && tasks.length === 0 ? (
                <LoadingBlock lines={3} />
              ) : tasks.length === 0 ? (
                <EmptyState title="No tasks yet">
                  {currentProjectId ? "Create a task to start." : "Select a project to see its tasks."}
                </EmptyState>
              ) : (
                tasks.map((task) => (
                  <button
                    key={task.id}
                    className="btn ghost"
                    style={{
                      display: "block",
                      textAlign: "left",
                      height: "auto",
                      padding: "8px 10px",
                      border: `1px solid ${task.id === activeId ? "var(--accent-border)" : "var(--border)"}`,
                      background: task.id === activeId ? "var(--accent-dim)" : "var(--bg-elevated)",
                      whiteSpace: "normal",
                    }}
                    onClick={() => setActiveId(task.id)}
                  >
                    <div className="row between" style={{ gap: 6 }}>
                      <span className="strong truncate">{task.title}</span>
                      <StatusBadge status={task.state} />
                    </div>
                    <div className="faint small" style={{ marginTop: 3 }}>
                      {formatTime(task.created_at)}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">How tasks run</div>
            <div className="panel-body small muted stack" style={{ gap: 6 }}>
              <div>1. The agent plans the task in short steps.</div>
              <div>2. Every tool request passes the scope and policy gate outside the model.</div>
              <div>3. Elevated tools pause for your approval, one action at a time.</div>
              <div>4. Findings start as drafts. Only you can set "Confirmed by User".</div>
              <div>5. Every action is written to the project audit trail.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
