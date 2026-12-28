import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { EvidencePage } from "./EvidencePage";
import { renderWithApp, resetUiStorage } from "../test/utils";

const mockGet = vi.fn();

vi.mock("../lib/api", () => ({
  api: {
    get: (...args: unknown[]) => mockGet(...args),
    post: vi.fn(),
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

const project = {
  id: "prj_1",
  name: "Acme Bounty",
  program: "",
  description: "",
  status: "active",
  created_at: "2026-01-01T00:00:00+00:00",
  updated_at: "2026-01-01T00:00:00+00:00",
  scope: null,
  counts: { findings: 0, evidence: 1, observations: 0, tasks: 0, notes: 0 },
};

const evidence = {
  id: "evd_1",
  project_id: "prj_1",
  finding_id: null,
  filename: "capture.txt",
  rel_path: "evidence/originals/evd_1__capture.txt",
  sha256: "a".repeat(64),
  size: 14,
  mime: "text/plain",
  source: "upload",
  kind: "original",
  derived_from: null,
  notes: "",
  created_at: "2026-01-01T00:00:00+00:00",
};

describe("EvidencePage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      if (path === "/api/projects") return Promise.resolve({ projects: [project] });
      if (path === "/api/evidence" || path.startsWith("/api/evidence?")) return Promise.resolve({ evidence: [evidence] });
      if (path === "/api/findings?project_id=prj_1") return Promise.resolve({ findings: [] });
      if (path === "/api/evidence/evd_1/preview") return Promise.resolve({ kind: "text", text: "hello evidence", truncated: false });
      if (path === "/api/evidence/evd_1/verify") {
        return Promise.resolve({ ok: true, status: "verified", expected_sha256: evidence.sha256, actual_sha256: evidence.sha256 });
      }
      return Promise.resolve({});
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("previews an evidence file and verifies its integrity", async () => {
    renderWithApp(<EvidencePage />, { initialPath: "/evidence" });
    expect(await screen.findByText("capture.txt")).toBeInTheDocument();
    fireEvent.click(screen.getAllByText("capture.txt")[0]);
    expect(await screen.findByText("hello evidence")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /verify integrity/i }));
    await waitFor(() => {
      expect(mockGet).toHaveBeenCalledWith("/api/evidence/evd_1/verify");
    });
    expect(await screen.findByText(/verified: file hash matches/i)).toBeInTheDocument();
  });
});
