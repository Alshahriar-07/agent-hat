import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, getBackendConfig, resetBackendConfigForTests } from "./api";

describe("api client", () => {
  beforeEach(() => {
    resetBackendConfigForTests();
    window.localStorage.clear();
    vi.stubEnv("VITE_AGENTHAT_BACKEND_URL", "http://127.0.0.1:9999");
    vi.stubEnv("VITE_AGENTHAT_API_TOKEN", "test-token");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    resetBackendConfigForTests();
  });

  it("sends the bearer token in the Authorization header and keeps it out of storage", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const data = await api.get<{ ok: boolean }>("/api/projects");
    expect(data.ok).toBe(true);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://127.0.0.1:9999/api/projects");
    expect((init.headers as Headers).get("Authorization")).toBe("Bearer test-token");
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    const cfg = await getBackendConfig();
    expect(cfg.token).toBe("test-token");
  });

  it("throws an ApiError from the error envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(
        () =>
          Promise.resolve(
            new Response(JSON.stringify({ error: { code: "out_of_scope", message: "Denied by scope." } }), { status: 403 }),
          ),
      ),
    );
    await expect(api.get("/api/findings")).rejects.toMatchObject({
      status: 403,
      code: "out_of_scope",
      message: "Denied by scope.",
    });
    await expect(api.get("/api/findings")).rejects.toBeInstanceOf(ApiError);
  });

  it("maps network failure to backend_unavailable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("network down")));
    await expect(api.get("/api/projects")).rejects.toMatchObject({ code: "backend_unavailable" });
  });

  it("sends JSON bodies for post requests", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ id: "p1" }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.post("/api/projects", { name: "Demo" });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ name: "Demo" }));
    expect((init.headers as Headers).get("Content-Type")).toBe("application/json");
  });
});
