import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { TerminalPage } from "./TerminalPage";
import { renderWithApp, resetUiStorage } from "../test/utils";

const mockGet = vi.fn();
const mockPost = vi.fn();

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
  openEventStream: vi.fn(),
}));

vi.mock("../components/TerminalView", () => ({
  TerminalView: ({ sessionId }: { sessionId: string }) => <div data-testid="terminal-view">{sessionId}</div>,
}));

const project = {
  id: "prj_1",
  name: "Acme Bounty",
  program: "",
  description: "",
  status: "active",
  created_at: "2026-01-01T00:00:00+00:00",
  updated_at: "2026-01-01T00:00:00+00:00",
  scope: null,
  counts: { findings: 0, evidence: 0, observations: 0, tasks: 0, notes: 0 },
};

const session = {
  id: "trm_1",
  project_id: "prj_1",
  shell: "powershell",
  title: "Acme Bounty · powershell",
  cwd: "C:/data/projects/prj_1/workspace",
  mode: "pty",
  status: "running",
  created_at: "2026-01-01T00:00:00+00:00",
};

describe("TerminalPage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      if (path === "/api/projects") return Promise.resolve({ projects: [project] });
      if (path === "/api/terminal/sessions?project_id=prj_1") return Promise.resolve({ sessions: [session] });
      return Promise.resolve({});
    });
    mockPost.mockResolvedValue({ ...session, id: "trm_2", shell: "cmd", title: "Acme Bounty · cmd" });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("shows existing terminal sessions and opens a new one", async () => {
    renderWithApp(<TerminalPage />, { initialPath: "/terminal" });
    expect(await screen.findByTestId("terminal-view")).toHaveTextContent("trm_1");
    expect(screen.getByText("Acme Bounty · powershell")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Shell"), { target: { value: "cmd" } });
    fireEvent.click(screen.getByRole("button", { name: /new terminal/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/terminal/sessions", {
        project_id: "prj_1",
        shell: "cmd",
        cols: 100,
        rows: 30,
      });
    });
    expect(await screen.findByText("Acme Bounty · cmd")).toBeInTheDocument();
  });
});
