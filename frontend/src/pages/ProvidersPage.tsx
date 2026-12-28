import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../lib/api";
import { providersApi } from "../lib/providers";
import type { ConnectionTestResult, ModelInfo, ProviderProfile, ProviderTypeInfo, RoleAssignment } from "../lib/types";
import { Modal, ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

export function ProvidersPage() {
  const toast = useToast();
  const [profiles, setProfiles] = useState<ProviderProfile[]>([]);
  const [types, setTypes] = useState<ProviderTypeInfo[]>([]);
  const [roles, setRoles] = useState<{ role: string; label: string; description: string }[]>([]);
  const [assignments, setAssignments] = useState<RoleAssignment[]>([]);
  const [defaults, setDefaults] = useState({ provider_profile_id: "", model: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modelsByProfile, setModelsByProfile] = useState<Record<string, ModelInfo[]>>({});
  const [testing, setTesting] = useState<Record<string, boolean>>({});
  const [testResults, setTestResults] = useState<Record<string, ConnectionTestResult>>({});
  const [loadingModels, setLoadingModels] = useState<Record<string, boolean>>({});
  const [modelsError, setModelsError] = useState<Record<string, string>>({});

  const [editing, setEditing] = useState<ProviderProfile | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [formType, setFormType] = useState("openai");
  const [formName, setFormName] = useState("");
  const [formEndpoint, setFormEndpoint] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [credentialFor, setCredentialFor] = useState<ProviderProfile | null>(null);
  const [credentialValue, setCredentialValue] = useState("");
  const [credentialBusy, setCredentialBusy] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<ProviderProfile | null>(null);
  const [defaultsDraft, setDefaultsDraft] = useState({ provider_profile_id: "", model: "" });
  const [savingDefaults, setSavingDefaults] = useState(false);
  const [savingAssignments, setSavingAssignments] = useState(false);

  const typeLabel = useCallback(
    (id: string) => types.find((item) => item.id === id)?.label ?? id,
    [types],
  );

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await providersApi.list();
      setProfiles(data.profiles);
      setTypes(data.types);
      setRoles(data.roles);
      setAssignments(data.assignments);
      setDefaults(data.defaults);
      setDefaultsDraft(data.defaults);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function loadModels(profileId: string) {
    setLoadingModels((prev) => ({ ...prev, [profileId]: true }));
    setModelsError((prev) => ({ ...prev, [profileId]: "" }));
    try {
      const data = await providersApi.models(profileId);
      setModelsByProfile((prev) => ({ ...prev, [profileId]: data.models }));
      toast(`${data.models.length} model(s) loaded.`, "success");
    } catch (err) {
      const message = errorMessage(err);
      setModelsError((prev) => ({ ...prev, [profileId]: message }));
      setModelsByProfile((prev) => ({ ...prev, [profileId]: [] }));
    } finally {
      setLoadingModels((prev) => ({ ...prev, [profileId]: false }));
    }
  }

  async function testProfile(profileId: string) {
    setTesting((prev) => ({ ...prev, [profileId]: true }));
    try {
      const result = await providersApi.test(profileId);
      setTestResults((prev) => ({ ...prev, [profileId]: result }));
      toast(result.ok ? `Connection OK${result.latency_ms ? ` (${result.latency_ms} ms)` : ""}.` : result.message, result.ok ? "success" : "error");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setTesting((prev) => ({ ...prev, [profileId]: false }));
    }
  }

  function openCreate() {
    setEditing(null);
    const first = types[0];
    setFormType(first?.id ?? "openai");
    setFormName("");
    setFormEndpoint(first?.default_base_url ?? "");
    setFormError(null);
    setShowForm(true);
  }

  function openEdit(profile: ProviderProfile) {
    setEditing(profile);
    setFormType(profile.provider_type);
    setFormName(profile.display_name);
    setFormEndpoint(profile.endpoint);
    setFormError(null);
    setShowForm(true);
  }

  function onTypeChange(value: string) {
    setFormType(value);
    const meta = types.find((item) => item.id === value);
    if (meta && (!editing || formEndpoint === "" || types.some((t) => t.default_base_url === formEndpoint))) {
      setFormEndpoint(meta.default_base_url);
    }
  }

  async function saveProfile() {
    if (!formEndpoint.trim()) {
      setFormError("Endpoint is required.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await providersApi.update(editing.id, { display_name: formName, endpoint: formEndpoint });
        toast("Provider updated.", "success");
      } else {
        await providersApi.create({ provider_type: formType, display_name: formName, endpoint: formEndpoint });
        toast("Provider added. Save an API key if this provider needs one.", "success");
      }
      setShowForm(false);
      await load();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function saveCredential() {
    if (!credentialFor) return;
    if (!credentialValue.trim()) {
      toast("Enter an API key first.", "error");
      return;
    }
    setCredentialBusy(true);
    try {
      await providersApi.setCredential(credentialFor.id, credentialValue);
      setCredentialValue("");
      setCredentialFor(null);
      toast("API key saved in the OS credential vault.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setCredentialBusy(false);
    }
  }

  async function removeCredential(profile: ProviderProfile) {
    try {
      await providersApi.removeCredential(profile.id);
      toast("API key removed.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  }

  async function deleteProfile() {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await providersApi.remove(deleteTarget.id);
      setDeleteTarget(null);
      toast("Provider removed.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  async function saveDefaults() {
    setSavingDefaults(true);
    try {
      const data = await providersApi.saveDefaults(defaultsDraft.provider_profile_id, defaultsDraft.model.trim());
      setDefaults(data);
      toast(data.provider_profile_id && data.model ? "Default model saved." : "Default model cleared.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSavingDefaults(false);
    }
  }

  function updateAssignment(role: string, patch: Partial<RoleAssignment>) {
    setAssignments((prev) => prev.map((item) => (item.role === role ? { ...item, ...patch } : item)));
  }

  async function saveAssignments() {
    setSavingAssignments(true);
    try {
      const data = await providersApi.saveAssignments(
        assignments.map((item) => ({
          role: item.role,
          provider_profile_id: item.provider_profile_id || null,
          model_id: item.model_id,
          settings: item.settings ?? {},
        })),
      );
      setAssignments(data.assignments);
      toast("Agent model assignments saved.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSavingAssignments(false);
    }
  }

  const defaultProfile = useMemo(
    () => profiles.find((profile) => profile.id === defaultsDraft.provider_profile_id) ?? null,
    [profiles, defaultsDraft.provider_profile_id],
  );
  const selectedType = types.find((item) => item.id === formType);

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Providers</h1>
          <div className="desc">
            Saved AI provider profiles, secure credentials, connection tests, and model assignment. Keys live only in the
            Windows Credential Manager and are never shown again after saving.
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={openCreate}>
            <Icon name="plus" size={14} /> Add provider
          </button>
        </div>
      </div>

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : loading && profiles.length === 0 ? (
        <div className="panel">
          <LoadingBlock lines={5} />
        </div>
      ) : (
        <>
          <div className="panel">
            <div className="panel-header">
              <span>Default model</span>
              <div className="right">
                {defaults.provider_profile_id && defaults.model ? (
                  <span className="badge ok">configured</span>
                ) : (
                  <span className="badge amber">not configured</span>
                )}
              </div>
            </div>
            <div className="panel-body">
              {profiles.length === 0 ? (
                <div className="banner">Add a provider profile first. You can use a local Ollama server without an API key.</div>
              ) : (
                <div className="row wrap" style={{ alignItems: "flex-end" }}>
                  <div className="field grow" style={{ marginBottom: 0, minWidth: 220 }}>
                    <label htmlFor="default-profile">Provider profile</label>
                    <select
                      id="default-profile"
                      className="select"
                      value={defaultsDraft.provider_profile_id}
                      onChange={(event) => setDefaultsDraft({ ...defaultsDraft, provider_profile_id: event.target.value })}
                    >
                      <option value="">None</option>
                      {profiles.map((profile) => (
                        <option key={profile.id} value={profile.id}>
                          {profile.display_name} ({typeLabel(profile.provider_type)})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field grow" style={{ marginBottom: 0, minWidth: 220 }}>
                    <label htmlFor="default-model">Model ID</label>
                    <input
                      id="default-model"
                      className="input mono"
                      list="default-model-list"
                      value={defaultsDraft.model}
                      onChange={(event) => setDefaultsDraft({ ...defaultsDraft, model: event.target.value })}
                      placeholder="e.g. gpt-4.1-mini, claude-sonnet-4-5, qwen3:4b"
                    />
                    <datalist id="default-model-list">
                      {(defaultProfile ? modelsByProfile[defaultProfile.id] ?? [] : []).map((model) => (
                        <option key={model.id} value={model.id} />
                      ))}
                    </datalist>
                  </div>
                  {defaultProfile ? (
                    <button
                      className="btn"
                      onClick={() => void loadModels(defaultProfile.id)}
                      disabled={Boolean(loadingModels[defaultProfile.id])}
                    >
                      {loadingModels[defaultProfile.id] ? "Loading..." : "Load models"}
                    </button>
                  ) : null}
                  <button className="btn primary" onClick={() => void saveDefaults()} disabled={savingDefaults}>
                    {savingDefaults ? "Saving..." : "Save default"}
                  </button>
                </div>
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span>Provider profiles</span>
              <div className="right">
                <span className="badge">{profiles.length}</span>
              </div>
            </div>
            <div className="panel-body flush">
              {profiles.length === 0 ? (
                <EmptyState title="No providers yet">
                  Add OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter, Groq, Ollama, llama.cpp, or a custom OpenAI-compatible
                  endpoint.
                </EmptyState>
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Endpoint</th>
                        <th>Credential</th>
                        <th>Status</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {profiles.map((profile) => {
                        const meta = types.find((item) => item.id === profile.provider_type);
                        const result = testResults[profile.id];
                        const needsKey = meta?.auth === "api_key";
                        return (
                          <tr key={profile.id}>
                            <td>
                              <div className="strong">{profile.display_name}</div>
                              <div className="faint small">Saved {formatTime(profile.created_at)}</div>
                            </td>
                            <td className="muted">{typeLabel(profile.provider_type)}</td>
                            <td className="mono small muted truncate" style={{ maxWidth: 260 }} title={profile.endpoint}>
                              {profile.endpoint}
                            </td>
                            <td>
                              {profile.has_credential ? (
                                <span className="badge ok">key saved</span>
                              ) : needsKey ? (
                                <span className="badge amber">no key</span>
                              ) : (
                                <span className="badge">not required</span>
                              )}
                            </td>
                            <td>
                              {testing[profile.id] ? (
                                <span className="badge accent">testing...</span>
                              ) : result ? (
                                <span className={`badge ${result.ok ? "ok" : "red"}`} title={result.message}>
                                  {result.ok ? "connected" : result.code.replace(/_/g, " ")}
                                </span>
                              ) : profile.last_test_status ? (
                                <span className={`badge ${profile.last_test_status === "ok" ? "ok" : "red"}`}>
                                  {profile.last_test_status === "ok" ? "connected" : profile.last_test_status.replace(/_/g, " ")}
                                </span>
                              ) : (
                                <span className="badge">not tested</span>
                              )}
                              {result && !result.ok ? <div className="faint small" style={{ marginTop: 3 }}>{result.message}</div> : null}
                              {modelsError[profile.id] ? <div className="faint small" style={{ marginTop: 3 }}>{modelsError[profile.id]}</div> : null}
                            </td>
                            <td>
                              <div className="row wrap" style={{ gap: 4 }}>
                                <button
                                  className="btn sm"
                                  onClick={() => void testProfile(profile.id)}
                                  disabled={Boolean(testing[profile.id])}
                                >
                                  Test
                                </button>
                                <button
                                  className="btn sm"
                                  onClick={() => void loadModels(profile.id)}
                                  disabled={Boolean(loadingModels[profile.id])}
                                >
                                  Models
                                </button>
                                <button
                                  className="btn sm"
                                  onClick={() => {
                                    setCredentialFor(profile);
                                    setCredentialValue("");
                                  }}
                                >
                                  {profile.has_credential ? "Replace key" : "Set key"}
                                </button>
                                {profile.has_credential ? (
                                  <button className="btn sm ghost" onClick={() => void removeCredential(profile)}>
                                    Remove key
                                  </button>
                                ) : null}
                                <button className="btn sm ghost" onClick={() => openEdit(profile)}>
                                  Edit
                                </button>
                                <button className="btn sm ghost" onClick={() => setDeleteTarget(profile)}>
                                  Delete
                                </button>
                              </div>
                              {(modelsByProfile[profile.id]?.length ?? 0) > 0 ? (
                                <div className="faint small mono" style={{ marginTop: 4 }}>
                                  {modelsByProfile[profile.id].length} models loaded
                                </div>
                              ) : null}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span>Agent model assignments</span>
              <div className="right">
                <button className="btn sm primary" onClick={() => void saveAssignments()} disabled={savingAssignments}>
                  {savingAssignments ? "Saving..." : "Save assignments"}
                </button>
              </div>
            </div>
            <div className="panel-body flush">
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Role</th>
                      <th>Provider profile</th>
                      <th>Model ID</th>
                    </tr>
                  </thead>
                  <tbody>
                    {roles.map((role) => {
                      const assignment = assignments.find((item) => item.role === role.role);
                      if (!assignment) return null;
                      const models = assignment.provider_profile_id
                        ? modelsByProfile[assignment.provider_profile_id] ?? []
                        : [];
                      return (
                        <tr key={role.role}>
                          <td>
                            <div className="strong">{role.label}</div>
                            <div className="faint small">{role.description}</div>
                          </td>
                          <td>
                            <select
                              className="select"
                              value={assignment.provider_profile_id ?? ""}
                              onChange={(event) =>
                                updateAssignment(role.role, { provider_profile_id: event.target.value || null, model_id: "" })
                              }
                              aria-label={`${role.label} provider`}
                            >
                              <option value="">Use default</option>
                              {profiles.map((profile) => (
                                <option key={profile.id} value={profile.id}>
                                  {profile.display_name}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td>
                            <input
                              className="input mono"
                              list={`models-${role.role}`}
                              value={assignment.model_id}
                              onChange={(event) => updateAssignment(role.role, { model_id: event.target.value })}
                              placeholder={assignment.provider_profile_id ? "Model ID" : "Use default model"}
                              disabled={!assignment.provider_profile_id}
                              aria-label={`${role.label} model`}
                            />
                            <datalist id={`models-${role.role}`}>
                              {models.map((model) => (
                                <option key={model.id} value={model.id} />
                              ))}
                            </datalist>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="panel-body small muted">
                Empty roles use the default provider and model. Specialist roles fall back to the main agent configuration.
              </div>
            </div>
          </div>
        </>
      )}

      {showForm ? (
        <Modal
          title={editing ? "Edit provider" : "Add provider"}
          onClose={() => setShowForm(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setShowForm(false)} disabled={saving}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void saveProfile()} disabled={saving}>
                {saving ? "Saving..." : editing ? "Save changes" : "Add provider"}
              </button>
            </>
          }
        >
          {formError ? <div className="banner error" style={{ marginBottom: 10 }}>{formError}</div> : null}
          <div className="field">
            <label htmlFor="provider-type">Provider type</label>
            <select
              id="provider-type"
              className="select"
              value={formType}
              onChange={(event) => onTypeChange(event.target.value)}
              disabled={Boolean(editing)}
            >
              {types.map((type) => (
                <option key={type.id} value={type.id}>
                  {type.label}
                  {type.local ? " (local)" : ""}
                </option>
              ))}
            </select>
            {selectedType ? <span className="hint">{selectedType.hint}</span> : null}
          </div>
          <div className="field">
            <label htmlFor="provider-name">Display name</label>
            <input
              id="provider-name"
              className="input"
              value={formName}
              onChange={(event) => setFormName(event.target.value)}
              placeholder={selectedType?.label ?? "My provider"}
            />
          </div>
          <div className="field">
            <label htmlFor="provider-endpoint">Endpoint base URL</label>
            <input
              id="provider-endpoint"
              className="input mono"
              value={formEndpoint}
              onChange={(event) => setFormEndpoint(event.target.value)}
              placeholder="https://api.example.com/v1"
            />
            <span className="hint">The base URL before /chat/completions, /api/chat, or the provider's native path.</span>
          </div>
          <div className="small muted">
            Save the API key after creating the profile. Keys go to the Windows Credential Manager, never to the database or logs.
          </div>
        </Modal>
      ) : null}

      {credentialFor ? (
        <Modal
          title={`API key for ${credentialFor.display_name}`}
          onClose={() => {
            setCredentialFor(null);
            setCredentialValue("");
          }}
          footer={
            <>
              <button
                className="btn ghost"
                onClick={() => {
                  setCredentialFor(null);
                  setCredentialValue("");
                }}
                disabled={credentialBusy}
              >
                Cancel
              </button>
              <button className="btn primary" onClick={() => void saveCredential()} disabled={credentialBusy}>
                {credentialBusy ? "Saving..." : "Save key"}
              </button>
            </>
          }
        >
          <div className="field">
            <label htmlFor="provider-key">API key</label>
            <input
              id="provider-key"
              className="input mono"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={credentialValue}
              onChange={(event) => setCredentialValue(event.target.value)}
              placeholder="Paste the key here"
              autoFocus
            />
            <span className="hint">
              Stored in the Windows Credential Manager. It is not written to the database, logs, or exports, and it cannot be
              read back from this screen.
            </span>
          </div>
        </Modal>
      ) : null}

      {deleteTarget ? (
        <ConfirmDialog
          title="Delete provider profile?"
          message={`This deletes "${deleteTarget.display_name}" and its saved API key. Agent roles that use it fall back to the default.`}
          confirmLabel="Delete provider"
          danger
          busy={saving}
          onConfirm={() => void deleteProfile()}
          onClose={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  );
}
