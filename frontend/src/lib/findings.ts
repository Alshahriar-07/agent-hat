import { api } from "./api";
import type { Finding } from "./types";

export const SEVERITIES = ["info", "low", "medium", "high", "critical"];
export const CONFIDENCES = ["low", "medium", "high"];
export const FINDING_STATUSES = [
  "draft",
  "needs_review",
  "confirmed",
  "report_ready",
  "submitted",
  "resolved",
  "duplicate",
  "not_applicable",
];
export const FINDING_STATUS_LABELS: Record<string, string> = {
  draft: "Draft",
  needs_review: "Needs Review",
  confirmed: "Confirmed by User",
  report_ready: "Report Ready",
  submitted: "Submitted",
  resolved: "Resolved",
  duplicate: "Duplicate",
  not_applicable: "Not Applicable",
};

export const findingsApi = {
  list: (projectId?: string | null) =>
    api.get<{ findings: Finding[] }>(`/api/findings${projectId ? `?project_id=${projectId}` : ""}`),
  get: (id: string) => api.get<Finding>(`/api/findings/${id}`),
  create: (body: Record<string, unknown>) => api.post<Finding>("/api/findings", body),
  update: (id: string, body: Record<string, unknown>) => api.patch<Finding>(`/api/findings/${id}`, body),
  remove: (id: string) => api.del<{ ok: boolean }>(`/api/findings/${id}`),
};
