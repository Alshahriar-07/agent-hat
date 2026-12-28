import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { FindingsPage } from "./FindingsPage";
import { renderWithApp, resetUiStorage } from "../test/utils";

const mockGet = vi.fn();
const mockPatch = vi.fn();

vi.mock("../lib/api", () => ({
  api: {
    get: (...args: unknown[]) => mockGet(...args),
    post: vi.fn(),
    put: vi.fn(),
    patch: (...args: unknown[]) => mockPatch(...args),
    del: vi.fn(),
    upload: vi.fn(),
    raw: vi.fn(),
  },
  errorMessage: (error: unknown) => (error instanceof Error ? error.message : String(error)),
  ApiError: class ApiError extends Error {},
  downloadFile: vi.fn(),
  openEventStream: vi.fn(),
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
  counts: { findings: 1, evidence: 0, observations: 0, tasks: 0, notes: 0 },
};

const draftFinding = {
  id: "fnd_1",
  project_id: "prj_1",
  task_id: "tsk_1",
  title: "Missing CSP header",
  category: "Headers",
  severity: "medium",
  confidence: "medium",
  status: "draft",
  status_label: "Draft",
  asset: "app.acme.test",
  description: "CSP header is missing.",
  impact: "Weaker XSS protection.",
  remediation: "Add Content-Security-Policy.",
  refs: [],
  observation_ids: [],
  created_at: "2026-01-01T00:00:00+00:00",
  updated_at: "2026-01-01T00:00:00+00:00",
};

describe("FindingsPage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      if (path === "/api/projects") return Promise.resolve({ projects: [project] });
      if (path.startsWith("/api/findings")) return Promise.resolve({ findings: [draftFinding] });
      return Promise.resolve({});
    });
    mockPatch.mockResolvedValue({ ...draftFinding, status: "confirmed", status_label: "Confirmed by User" });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("lists findings and lets the user confirm a draft", async () => {
    renderWithApp(<FindingsPage />, { initialPath: "/findings" });
    expect(await screen.findByText("Missing CSP header")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Missing CSP header"));
    const confirm = await screen.findByRole("button", { name: /confirm by user/i });
    fireEvent.click(confirm);
    await waitFor(() => {
      expect(mockPatch).toHaveBeenCalledWith("/api/findings/fnd_1", { status: "confirmed" });
    });
  });
});
