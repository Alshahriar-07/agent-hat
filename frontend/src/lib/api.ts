export interface BackendConfig {
  baseUrl: string;
  token: string;
}

let cachedConfig: BackendConfig | null = null;

/** Clear the in-memory backend config (tests only). */
export function resetBackendConfigForTests(): void {
  cachedConfig = null;
}

/**
 * Load the backend connection details from the Tauri shell.
 * The token is kept in module memory only: never localStorage, sessionStorage, or IndexedDB.
 */
export async function getBackendConfig(): Promise<BackendConfig> {
  if (cachedConfig) return cachedConfig;
  try {
    const core = await import("@tauri-apps/api/core");
    const cfg = await core.invoke<{ baseUrl?: string; token?: string }>("get_backend_config");
    if (cfg && cfg.baseUrl) {
      cachedConfig = { baseUrl: cfg.baseUrl, token: cfg.token ?? "" };
      return cachedConfig;
    }
  } catch {
    // Not running inside the Tauri shell (tests or plain browser preview).
  }
  const envUrl = import.meta.env.VITE_AGENTHAT_BACKEND_URL as string | undefined;
  const envToken = import.meta.env.VITE_AGENTHAT_API_TOKEN as string | undefined;
  if (envUrl) {
    cachedConfig = { baseUrl: envUrl, token: envToken ?? "" };
    return cachedConfig;
  }
  throw new ApiError(0, "backend_unavailable", "Backend configuration is not available.");
}

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const cfg = await getBackendConfig();
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${cfg.token}`);
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${cfg.baseUrl}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "backend_unavailable", "Cannot reach the AgentHat backend.");
  }
  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    const err = (data as { error?: { code?: string; message?: string; details?: unknown } } | null)?.error;
    throw new ApiError(
      response.status,
      err?.code ?? "http_error",
      err?.message ?? `Request failed (${response.status}).`,
      err?.details,
    );
  }
  return data as T;
}

function jsonBody(body: unknown): string | undefined {
  return body === undefined ? undefined : JSON.stringify(body);
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path),
  post: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: "POST", body: jsonBody(body) }),
  put: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: "PUT", body: jsonBody(body) }),
  patch: <T>(path: string, body?: unknown) => apiRequest<T>(path, { method: "PATCH", body: jsonBody(body) }),
  del: <T>(path: string) => apiRequest<T>(path, { method: "DELETE" }),
  upload: <T>(path: string, form: FormData) => apiRequest<T>(path, { method: "POST", body: form }),
  raw: apiRequest,
};

/** Download a binary or text response with the bearer token, then save it with the given filename. */
export async function downloadFile(
  path: string,
  fallbackName: string,
  method: "GET" | "POST" = "GET",
): Promise<void> {
  const cfg = await getBackendConfig();
  let response: Response;
  try {
    response = await fetch(`${cfg.baseUrl}${path}`, {
      method,
      headers: { Authorization: `Bearer ${cfg.token}` },
    });
  } catch {
    throw new ApiError(0, "backend_unavailable", "Cannot reach the AgentHat backend.");
  }
  if (!response.ok) {
    let message = `Download failed (${response.status}).`;
    let code = "download_failed";
    try {
      const data = await response.json();
      if (data?.error?.message) message = data.error.message;
      if (data?.error?.code) code = data.error.code;
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(response.status, code, message);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const filename = match?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}

export interface SseEvent {
  event: string;
  data: any;
}

/** Open a Server-Sent Events stream with the bearer token attached. */
export async function openEventStream(
  path: string,
  onEvent: (event: SseEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const cfg = await getBackendConfig();
  let response: Response;
  try {
    response = await fetch(`${cfg.baseUrl}${path}`, {
      headers: { Authorization: `Bearer ${cfg.token}`, Accept: "text/event-stream" },
      signal,
    });
  } catch (error) {
    if (signal?.aborted) return;
    throw new ApiError(0, "backend_unavailable", "Cannot reach the AgentHat backend.");
  }
  if (!response.ok || !response.body) {
    throw new ApiError(response.status, "stream_failed", "Could not open the event stream.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let index = buffer.indexOf("\n\n");
      while (index >= 0) {
        const raw = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        let event = "message";
        const dataLines: string[] = [];
        for (const line of raw.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
        }
        if (dataLines.length > 0) {
          const text = dataLines.join("\n");
          let data: unknown = text;
          try {
            data = JSON.parse(text);
          } catch {
            data = text;
          }
          onEvent({ event, data });
        }
        index = buffer.indexOf("\n\n");
      }
    }
  } catch {
    if (!signal?.aborted) {
      // stream closed unexpectedly; caller can reconnect
    }
  }
}
