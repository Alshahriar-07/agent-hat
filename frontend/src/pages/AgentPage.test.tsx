import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AgentPage } from "./AgentPage";
import { renderWithApp, resetUiStorage } from "../test/utils";

const mockGet = vi.fn();
const mockPost = vi.fn();
const mockStream = vi.fn();

vi.mock("../lib/api", () => ({
  api: {
    get: (...args: unknown[]) => mockGet(...args),
    post: (...args: unknown[]) => mockPost(...args),
    put: vi.fn(),
    patch: vi.fn(),
    del: vi.fn(),
    upload: vi.fn(),
    raw: vi.fn(),
  },
  errorMessage: (error: unknown) => (error instanceof Error ? error.message : String(error)),
  ApiError: class ApiError extends Error {},
  downloadFile: vi.fn(),
  openEventStream: (...args: unknown[]) => mockStream(...args),
}));

const project = {
  id: "prj_1",
  name: "Acme Bounty",
  program: "Acme",
  description: "",
  status: "active",
  created_at: "2026-01-01T00:00:00+00:00",
  updated_at: "2026-01-02T00:00:00+00:00",
  scope: { id: "s1", project_id: "prj_1", version: 1, allow_rules: ["*.acme.test"], deny_rules: [], constraints: {}, confirmed: true, confirmed_at: "2026-01-01T00:00:00+00:00", created_at: "2026-01-01T00:00:00+00:00" },
  counts: { findings: 0, evidence: 0, observations: 0, tasks: 1, notes: 0 },
};

const waitingTask = {
  id: "tsk_1",
  project_id: "prj_1",
  scope_version_id: "s1",
  title: "Scan app",
  prompt: "Check the app",
  state: "waiting_approval",
  error: null,
  created_at: "2026-01-01T00:00:00+00:00",
  updated_at: "2026-01-01T00:00:10+00:00",
  finished_at: null,
  steps: [
    {
      id: "stp_1",
      task_id: "tsk_1",
      sequence: 1,
      label: "Run nmap",
      state: "waiting_approval",
      tool_name: "run_external_tool",
      tool_args: { tool: "nmap", target: "app.acme.test" },
      result: null,
      created_at: "2026-01-01T00:00:00+00:00",
      updated_at: "2026-01-01T00:00:10+00:00",
    },
  ],
  pending_approval: {
    step_id: "stp_1",
    tool_name: "run_external_tool",
    args: { tool: "nmap", target: "app.acme.test" },
    reason: "Tool 'run_external_tool' requires explicit user approval.",
  },
};

describe("AgentPage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockStream.mockResolvedValue(undefined);
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") {
        return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      }
      if (path === "/api/projects") return Promise.resolve({ projects: [project] });
      if (path === "/api/providers") {
        return Promise.resolve({
          profiles: [{ id: "prv_1", provider_type: "openai", has_credential: true }],
          defaults: { provider_profile_id: "prv_1", model: "gpt-test" },
        });
      }
      if (path === "/api/agent/tasks" || path.startsWith("/api/agent/tasks?")) return Promise.resolve({ tasks: [waitingTask] });
      if (path === "/api/agent/tasks/tsk_1") return Promise.resolve(waitingTask);
      if (path === "/api/agent/tasks/tsk_2") return Promise.resolve({ ...waitingTask, id: "tsk_2", state: "planning", steps: [], pending_approval: null });
      return Promise.resolve({});
    });
    mockPost.mockResolvedValue({ ...waitingTask, state: "running" });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("shows the approval card and approves the pending step", async () => {
    renderWithApp(<AgentPage />, { initialPath: "/agent" });
    expect(await screen.findByRole("alertdialog", { name: /tool approval required/i })).toBeInTheDocument();
    expect(screen.getAllByText("run_external_tool").length).toBeGreaterThan(0);
    expect(screen.getByText(/requires explicit user approval/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /approve once/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/agent/tasks/tsk_1/approve", { step_id: "stp_1" });
    });
    expect(mockStream).toHaveBeenCalledWith(
      "/api/agent/tasks/tsk_1/events",
      expect.any(Function),
      expect.any(AbortSignal),
    );
  });

  it("rejects the pending step", async () => {
    renderWithApp(<AgentPage />, { initialPath: "/agent" });
    await screen.findByRole("alertdialog", { name: /tool approval required/i });
    fireEvent.click(screen.getByRole("button", { name: /reject/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/agent/tasks/tsk_1/reject", { step_id: "stp_1" });
    });
  });

  it("creates and starts a new task from the composer", async () => {
    mockPost.mockImplementation((path: string) => {
      if (path === "/api/agent/tasks") return Promise.resolve({ ...waitingTask, id: "tsk_2", state: "draft" });
      if (path === "/api/agent/tasks/tsk_2/start") return Promise.resolve({ ...waitingTask, id: "tsk_2", state: "planning" });
      return Promise.resolve({});
    });
    renderWithApp(<AgentPage />, { initialPath: "/agent" });
    await screen.findByRole("alertdialog", { name: /tool approval required/i });
    fireEvent.change(screen.getByLabelText("Task prompt"), { target: { value: "Review headers" } });
    fireEvent.click(screen.getByRole("button", { name: /create and start task/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/agent/tasks", { project_id: "prj_1", prompt: "Review headers", title: "" });
    });
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/agent/tasks/tsk_2/start");
    });
  });
});
