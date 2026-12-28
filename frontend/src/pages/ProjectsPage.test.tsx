import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { ProjectsPage } from "./ProjectsPage";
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

const projects = [
  {
    id: "prj_1",
    name: "Acme Bounty",
    program: "Acme",
    description: "Web app program",
    status: "active",
    created_at: "2026-01-01T00:00:00+00:00",
    updated_at: "2026-01-02T00:00:00+00:00",
    scope: { id: "s1", project_id: "prj_1", version: 1, allow_rules: ["*.acme.test"], deny_rules: [], constraints: {}, confirmed: true, confirmed_at: "2026-01-02T00:00:00+00:00", created_at: "2026-01-01T00:00:00+00:00" },
    counts: { findings: 2, evidence: 1, observations: 3, tasks: 1, notes: 0 },
  },
];

describe("ProjectsPage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") {
        return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      }
      if (path === "/api/projects") return Promise.resolve({ projects });
      return Promise.resolve({});
    });
    mockPost.mockResolvedValue({ ...projects[0], id: "prj_2", name: "New Engagement" });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("lists projects and shows scope state", async () => {
    renderWithApp(
      <Routes>
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<div>Project detail view</div>} />
      </Routes>,
      { initialPath: "/projects" },
    );
    expect(await screen.findByText("Acme Bounty")).toBeInTheDocument();
    expect(screen.getByText("v1 confirmed")).toBeInTheDocument();
    expect(screen.getByText("Web app program")).toBeInTheDocument();
  });

  it("creates a project and navigates to its detail page", async () => {
    renderWithApp(
      <Routes>
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:projectId" element={<div>Project detail view</div>} />
      </Routes>,
      { initialPath: "/projects" },
    );
    await screen.findByText("Acme Bounty");
    fireEvent.click(screen.getByRole("button", { name: /new project/i }));
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "New Engagement" } });
    fireEvent.click(screen.getByRole("button", { name: /create project/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/projects", { name: "New Engagement", program: "", description: "" });
    });
    expect(await screen.findByText("Project detail view")).toBeInTheDocument();
  });
});
