import { api } from "./api";
import type { AgentTask } from "./types";

export const ACTIVE_STATES = new Set(["planning", "running", "waiting_approval"]);
export const TERMINAL_STATES = new Set(["completed", "failed", "cancelled"]);

export const agentApi = {
  list: (projectId?: string | null) =>
    api.get<{ tasks: AgentTask[] }>(`/api/agent/tasks${projectId ? `?project_id=${projectId}` : ""}`),
  get: (id: string) => api.get<AgentTask>(`/api/agent/tasks/${id}`),
  create: (project_id: string, prompt: string, title = "") =>
    api.post<AgentTask>("/api/agent/tasks", { project_id, prompt, title }),
  start: (id: string) => api.post<AgentTask>(`/api/agent/tasks/${id}/start`),
  pause: (id: string) => api.post<AgentTask>(`/api/agent/tasks/${id}/pause`),
  resume: (id: string) => api.post<AgentTask>(`/api/agent/tasks/${id}/resume`),
  cancel: (id: string) => api.post<AgentTask>(`/api/agent/tasks/${id}/cancel`),
  approve: (id: string, step_id: string) =>
    api.post<AgentTask>(`/api/agent/tasks/${id}/approve`, { step_id }),
  reject: (id: string, step_id: string) =>
    api.post<AgentTask>(`/api/agent/tasks/${id}/reject`, { step_id }),
};
