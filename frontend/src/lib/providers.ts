import { api } from "./api";
import type {
  ConnectionTestResult,
  ModelInfo,
  ProviderProfile,
  ProviderTypeInfo,
  RoleAssignment,
} from "./types";

export interface ProvidersResponse {
  profiles: ProviderProfile[];
  types: ProviderTypeInfo[];
  defaults: { provider_profile_id: string; model: string };
  roles: { role: string; label: string; description: string }[];
  assignments: RoleAssignment[];
}

export const providersApi = {
  list: () => api.get<ProvidersResponse>("/api/providers"),
  create: (body: { provider_type: string; display_name: string; endpoint: string }) =>
    api.post<ProviderProfile>("/api/providers", body),
  update: (id: string, body: { display_name?: string; endpoint?: string }) =>
    api.patch<ProviderProfile>(`/api/providers/${id}`, body),
  remove: (id: string) => api.del<{ ok: boolean }>(`/api/providers/${id}`),
  setCredential: (id: string, apiKey: string) =>
    api.put<{ ok: boolean; has_credential: boolean }>(`/api/providers/${id}/credential`, { api_key: apiKey }),
  removeCredential: (id: string) =>
    api.del<{ ok: boolean; has_credential: boolean }>(`/api/providers/${id}/credential`),
  test: (id: string) => api.post<ConnectionTestResult>(`/api/providers/${id}/test`),
  models: (id: string) => api.get<{ models: ModelInfo[] }>(`/api/providers/${id}/models`),
  saveDefaults: (provider_profile_id: string, model: string) =>
    api.put<{ provider_profile_id: string; model: string }>("/api/model-defaults", {
      provider_profile_id,
      model,
    }),
  saveAssignments: (
    assignments: { role: string; provider_profile_id: string | null; model_id: string; settings: Record<string, unknown> }[],
  ) => api.put<{ assignments: RoleAssignment[] }>("/api/model-assignments", { assignments }),
};
