import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { ProvidersPage } from "./ProvidersPage";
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

const providersPayload = {
  profiles: [
    {
      id: "prv_1",
      provider_type: "openai",
      display_name: "Work OpenAI",
      endpoint: "https://api.openai.com/v1",
      has_credential: true,
      last_test_status: null,
      last_test: null,
      metadata: {},
      created_at: "2026-01-01T00:00:00+00:00",
      updated_at: "2026-01-01T00:00:00+00:00",
    },
  ],
  types: [
    { id: "openai", label: "OpenAI", default_base_url: "https://api.openai.com/v1", auth: "api_key", supports_model_list: true, local: false, hint: "API key from platform.openai.com." },
    { id: "ollama", label: "Ollama", default_base_url: "http://127.0.0.1:11434", auth: "none", supports_model_list: true, local: true, hint: "Local Ollama server." },
  ],
  defaults: { provider_profile_id: "prv_1", model: "gpt-test" },
  roles: [{ role: "main", label: "Main agent", description: "Plans tasks." }],
  assignments: [{ role: "main", label: "Main agent", description: "Plans tasks.", provider_profile_id: null, model_id: "", settings: {} }],
};

describe("ProvidersPage", () => {
  beforeEach(() => {
    resetUiStorage();
    mockGet.mockImplementation((path: string) => {
      if (path === "/api/system/info") return Promise.resolve({ name: "AgentHat", version: "0.1.0", data_dir: "x", dev_mode: true });
      if (path === "/api/projects") return Promise.resolve({ projects: [] });
      if (path === "/api/providers") return Promise.resolve(providersPayload);
      return Promise.resolve({});
    });
    mockPost.mockResolvedValue({ ok: true, code: "ok", message: "Connected. 1 model(s) available.", models_count: 1, latency_ms: 12 });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("renders saved providers and tests a connection", async () => {
    renderWithApp(<ProvidersPage />);
    expect((await screen.findAllByText("Work OpenAI")).length).toBeGreaterThan(0);
    expect(screen.getByText("key saved")).toBeInTheDocument();
    expect(screen.getByText("configured")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^test$/i }));
    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith("/api/providers/prv_1/test");
    });
  });

  it("opens the add provider dialog with endpoint presets", async () => {
    renderWithApp(<ProvidersPage />);
    await screen.findAllByText("Work OpenAI");
    fireEvent.click(screen.getByRole("button", { name: /add provider/i }));
    expect(await screen.findByRole("dialog", { name: "Add provider" })).toBeInTheDocument();
    expect(screen.getByLabelText("Endpoint base URL")).toHaveValue("https://api.openai.com/v1");
  });
});
