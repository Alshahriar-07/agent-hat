import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../lib/api";
import type { AuditEvent, Note, Project, ScopeVersion } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, StatusBadge, formatTime } from "../components/states";
import { useToast } from "../components/Toast";

type Tab = "overview" | "scope" | "notes" | "activity" | "settings";

export function ProjectDetailPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { refresh: refreshProjects, setCurrentProjectId } = useProjects();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    try {
      const data = await api.get<Project>(`/api/projects/${projectId}`);
      setProject(data);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !project) {
    return (
      <div className="panel">
        <LoadingBlock lines={6} />
      </div>
    );
  }
  if (error && !project) {
    return (
      <div className="panel">
        <ErrorState message={error} onRetry={() => void load()} />
      </div>
    );
  }
  if (!project) return null;

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>
            {project.name} <StatusBadge status={project.status} />
          </h1>
          <div className="desc">
            {project.program || "No program"} · <span className="mono">{project.id}</span>
          </div>
        </div>
        <div className="actions">
          <button
            className="btn"
            onClick={() => {
              setCurrentProjectId(project.id);
              toast("Selected as current project.", "success");
            }}
          >
            Set as current
          </button>
          <button className="btn primary" onClick={() => navigate("/agent")}>
            Open Agent
          </button>
        </div>
      </div>

      <div className="tabs" role="tablist">
        {(["overview", "scope", "notes", "activity", "settings"] as Tab[]).map((item) => (
          <button
            key={item}
            role="tab"
            aria-selected={tab === item}
            className={`tab${tab === item ? " active" : ""}`}
            onClick={() => setTab(item)}
          >
            {item[0].toUpperCase() + item.slice(1)}
          </button>
        ))}
      </div>

      {tab === "overview" ? <ProjectOverview project={project} /> : null}
      {tab === "scope" ? <ScopeTab project={project} onChanged={() => void load()} /> : null}
      {tab === "notes" ? <NotesTab project={project} /> : null}
      {tab === "activity" ? <ActivityTab project={project} /> : null}
      {tab === "settings" ? (
        <SettingsTab
          project={project}
          onChanged={async () => {
            await load();
            await refreshProjects();
          }}
          onDeleted={async () => {
            await refreshProjects();
            navigate("/projects");
          }}
        />
      ) : null}
    </div>
  );
}

function ProjectOverview({ project }: { project: Project }) {
  const scope = project.scope;
  return (
    <div className="split">
      <div className="stack">
        <div className="panel">
          <div className="panel-header">Details</div>
          <div className="panel-body">
            <dl className="kv">
              <dt>Program</dt>
              <dd>{project.program || "-"}</dd>
              <dt>Description</dt>
              <dd>{project.description || "-"}</dd>
              <dt>Created</dt>
              <dd>{formatTime(project.created_at)}</dd>
              <dt>Updated</dt>
              <dd>{formatTime(project.updated_at)}</dd>
            </dl>
          </div>
        </div>
        <div className="panel">
          <div className="panel-header">Scope summary</div>
          <div className="panel-body">
            {!scope ? (
              <div className="banner">No scope defined. Define and confirm scope on the Scope tab before running the agent.</div>
            ) : (
              <div className="stack" style={{ gap: 8 }}>
                <div className="row">
                  <span className="strong">Version {scope.version}</span>
                  {scope.confirmed ? <span className="badge ok">confirmed</span> : <span className="badge amber">not confirmed</span>}
                </div>
                <div>
                  <div className="faint small">Allow rules</div>
                  <div className="pill-list" style={{ marginTop: 4 }}>
                    {scope.allow_rules.length === 0 ? (
                      <span className="muted small">None</span>
                    ) : (
                      scope.allow_rules.map((rule) => (
                        <span key={rule} className="badge green">
                          {rule}
                        </span>
                      ))
                    )}
                  </div>
                </div>
                <div>
                  <div className="faint small">Exclusions</div>
                  <div className="pill-list" style={{ marginTop: 4 }}>
                    {scope.deny_rules.length === 0 ? (
                      <span className="muted small">None</span>
                    ) : (
                      scope.deny_rules.map((rule) => (
                        <span key={rule} className="badge red">
                          {rule}
                        </span>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
      <div className="stack">
        <div className="panel">
          <div className="panel-header">Counts</div>
          <div className="panel-body">
            <dl className="kv">
              <dt>Tasks</dt>
              <dd>{project.counts?.tasks ?? 0}</dd>
              <dt>Observations</dt>
              <dd>{project.counts?.observations ?? 0}</dd>
              <dt>Findings</dt>
              <dd>{project.counts?.findings ?? 0}</dd>
              <dt>Evidence</dt>
              <dd>{project.counts?.evidence ?? 0}</dd>
              <dt>Notes</dt>
              <dd>{project.counts?.notes ?? 0}</dd>
            </dl>
          </div>
        </div>
        <div className="panel">
          <div className="panel-header">Workspaces</div>
          <div className="panel-body stack" style={{ gap: 8 }}>
            <Link to="/recon">Recon observations</Link>
            <Link to="/findings">Findings</Link>
            <Link to="/evidence">Evidence</Link>
            <Link to="/reports">Reports</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function ScopeTab({ project, onChanged }: { project: Project; onChanged: () => void }) {
  const toast = useToast();
  const [allow, setAllow] = useState((project.scope?.allow_rules ?? []).join("\n"));
  const [deny, setDeny] = useState((project.scope?.deny_rules ?? []).join("\n"));
  const [versions, setVersions] = useState<ScopeVersion[]>(project.scope ? [project.scope] : []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api
      .get<{ versions: ScopeVersion[] }>(`/api/projects/${project.id}/scope/versions`)
      .then((data) => setVersions(data.versions))
      .catch(() => undefined);
  }, [project.id]);

  async function saveVersion() {
    const allowRules = allow
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    const denyRules = deny
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    setBusy(true);
    setError(null);
    try {
      const created = await api.post<ScopeVersion>(`/api/projects/${project.id}/scope/versions`, {
        allow_rules: allowRules,
        deny_rules: denyRules,
        constraints: {},
      });
      toast(`Scope version ${created.version} saved. Confirm it to activate.`, "success");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function confirmVersion(versionId: string) {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/projects/${project.id}/scope/versions/${versionId}/confirm`);
      toast("Scope confirmed.", "success");
      onChanged();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="split">
      <div className="panel">
        <div className="panel-header">Edit scope (new version)</div>
        <div className="panel-body">
          {error ? <div className="banner error" style={{ marginBottom: 10 }}>{error}</div> : null}
          <div className="field">
            <label htmlFor="allow-rules">Allow rules (one per line)</label>
            <textarea
              id="allow-rules"
              className="textarea mono"
              rows={7}
              placeholder={"*.example.com\napi.example.org\n10.10.0.0/24"}
              value={allow}
              onChange={(event) => setAllow(event.target.value)}
            />
            <span className="hint">Hostnames, wildcards (*.domain), IPs, CIDRs, or http(s) URLs. Ports are supported.</span>
          </div>
          <div className="field">
            <label htmlFor="deny-rules">Exclusions (one per line)</label>
            <textarea
              id="deny-rules"
              className="textarea mono"
              rows={4}
              placeholder={"admin.example.com"}
              value={deny}
              onChange={(event) => setDeny(event.target.value)}
            />
            <span className="hint">Exclusions always win over allow rules. Edits create a new unconfirmed version.</span>
          </div>
          <button className="btn primary" onClick={() => void saveVersion()} disabled={busy}>
            {busy ? "Saving..." : "Save as new version"}
          </button>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">Versions</div>
        <div className="panel-body flush">
          {versions.length === 0 ? (
            <EmptyState title="No scope versions">Save a scope version to get started.</EmptyState>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>Ver</th>
                  <th>Rules</th>
                  <th>State</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {versions.map((version) => (
                  <tr key={version.id}>
                    <td className="mono">v{version.version}</td>
                    <td className="small muted">
                      {version.allow_rules.length} allow · {version.deny_rules.length} deny
                    </td>
                    <td>
                      {version.confirmed ? <span className="badge ok">confirmed</span> : <span className="badge amber">unconfirmed</span>}
                    </td>
                    <td>
                      {!version.confirmed && version.id === versions[0]?.id ? (
                        <button className="btn sm primary" onClick={() => void confirmVersion(version.id)} disabled={busy}>
                          Confirm
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="panel-body small muted">
            Only the latest version can be confirmed. The backend policy engine checks every target against the confirmed scope.
          </div>
        </div>
      </div>
    </div>
  );
}

function NotesTab({ project }: { project: Project }) {
  const toast = useToast();
  const [notes, setNotes] = useState<Note[]>([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ notes: Note[] }>(`/api/projects/${project.id}/notes`);
      setNotes(data.notes);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setLoading(false);
    }
  }, [project.id, toast]);

  useEffect(() => {
    void load();
  }, [load]);

  async function saveNote() {
    if (!title.trim()) {
      toast("Note title is required.", "error");
      return;
    }
    setBusy(true);
    try {
      if (editingId) {
        await api.patch(`/api/notes/${editingId}`, { title, content });
        toast("Note updated.", "success");
      } else {
        await api.post(`/api/projects/${project.id}/notes`, { title, content });
        toast("Note added.", "success");
      }
      setTitle("");
      setContent("");
      setEditingId(null);
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function removeNote(id: string) {
    try {
      await api.del(`/api/notes/${id}`);
      await load();
      toast("Note deleted.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  }

  return (
    <div className="split">
      <div className="panel">
        <div className="panel-header">{editingId ? "Edit note" : "New note"}</div>
        <div className="panel-body">
          <div className="field">
            <label htmlFor="note-title">Title</label>
            <input id="note-title" className="input" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Engagement context" />
          </div>
          <div className="field">
            <label htmlFor="note-content">Content</label>
            <textarea
              id="note-content"
              className="textarea"
              rows={7}
              value={content}
              onChange={(event) => setContent(event.target.value)}
              placeholder="Testing rules, contact points, login notes..."
            />
            <span className="hint">Do not paste secrets here. Notes are sent to the agent as project context.</span>
          </div>
          <div className="row">
            <button className="btn primary" onClick={() => void saveNote()} disabled={busy}>
              {editingId ? "Update note" : "Add note"}
            </button>
            {editingId ? (
              <button
                className="btn ghost"
                onClick={() => {
                  setEditingId(null);
                  setTitle("");
                  setContent("");
                }}
              >
                Cancel
              </button>
            ) : null}
          </div>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">Notes</div>
        <div className="panel-body stack" style={{ gap: 8 }}>
          {loading ? (
            <LoadingBlock lines={3} />
          ) : notes.length === 0 ? (
            <EmptyState title="No notes yet">Project notes appear here and are available to the agent.</EmptyState>
          ) : (
            notes.map((note) => (
              <div key={note.id} className="panel" style={{ background: "var(--bg-elevated)" }}>
                <div className="panel-body">
                  <div className="row between">
                    <span className="strong">{note.title}</span>
                    <span className="faint small">{formatTime(note.updated_at)}</span>
                  </div>
                  <p className="muted small" style={{ margin: "6px 0", whiteSpace: "pre-wrap" }}>
                    {note.content || "(empty)"}
                  </p>
                  <div className="row" style={{ gap: 4 }}>
                    <button
                      className="btn sm ghost"
                      onClick={() => {
                        setEditingId(note.id);
                        setTitle(note.title);
                        setContent(note.content);
                      }}
                    >
                      Edit
                    </button>
                    <button className="btn sm ghost" onClick={() => void removeNote(note.id)}>
                      Delete
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

function ActivityTab({ project }: { project: Project }) {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .get<{ audit: AuditEvent[] }>(`/api/projects/${project.id}/activity?limit=100`)
      .then((data) => setEvents(data.audit))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [project.id]);

  return (
    <div className="panel">
      <div className="panel-header">Activity and audit</div>
      <div className="panel-body flush">
        {loading ? (
          <LoadingBlock />
        ) : error ? (
          <ErrorState message={error} />
        ) : events.length === 0 ? (
          <EmptyState title="No activity yet" />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Decision</th>
                  <th>Resource</th>
                </tr>
              </thead>
              <tbody>
                {events.map((event) => (
                  <tr key={event.id}>
                    <td className="muted small">{formatTime(event.created_at)}</td>
                    <td className="mono">{event.actor}</td>
                    <td>{event.action}</td>
                    <td>
                      <span className={`badge ${event.decision === "allow" ? "green" : event.decision === "deny" ? "red" : "amber"}`}>
                        {event.decision}
                      </span>
                    </td>
                    <td className="mono muted small">
                      {event.resource_type}:{event.resource_id}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function SettingsTab({
  project,
  onChanged,
  onDeleted,
}: {
  project: Project;
  onChanged: () => Promise<void>;
  onDeleted: () => Promise<void>;
}) {
  const toast = useToast();
  const [name, setName] = useState(project.name);
  const [program, setProgram] = useState(project.program);
  const [description, setDescription] = useState(project.description);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function save() {
    setBusy(true);
    try {
      await api.patch(`/api/projects/${project.id}`, { name, program, description });
      toast("Project saved.", "success");
      await onChanged();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function toggleArchive() {
    setBusy(true);
    try {
      await api.post(`/api/projects/${project.id}/archive?archived=${project.status === "active"}`);
      toast(project.status === "active" ? "Project archived." : "Project restored.", "success");
      await onChanged();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function deleteProject() {
    setBusy(true);
    try {
      await api.del(`/api/projects/${project.id}?confirm=true`);
      toast("Project deleted.", "success");
      await onDeleted();
    } catch (err) {
      toast(errorMessage(err), "error");
      setBusy(false);
      setConfirmDelete(false);
    }
  }

  return (
    <div className="stack" style={{ maxWidth: 620 }}>
      <div className="panel">
        <div className="panel-header">Project settings</div>
        <div className="panel-body">
          <div className="field">
            <label htmlFor="edit-name">Name</label>
            <input id="edit-name" className="input" value={name} onChange={(event) => setName(event.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="edit-program">Program</label>
            <input id="edit-program" className="input" value={program} onChange={(event) => setProgram(event.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="edit-desc">Description</label>
            <textarea id="edit-desc" className="textarea" rows={4} value={description} onChange={(event) => setDescription(event.target.value)} />
          </div>
          <button className="btn primary" onClick={() => void save()} disabled={busy || !name.trim()}>
            Save changes
          </button>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">Lifecycle</div>
        <div className="panel-body row wrap">
          <button className="btn" onClick={() => void toggleArchive()} disabled={busy}>
            {project.status === "active" ? "Archive project" : "Restore project"}
          </button>
          <button className="btn danger" onClick={() => setConfirmDelete(true)} disabled={busy}>
            Delete project
          </button>
          <span className="small muted">Deleting removes the project, its notes, findings, evidence, and workspace files.</span>
        </div>
      </div>
      {confirmDelete ? (
        <ConfirmDialog
          title="Delete project?"
          message={`This permanently deletes "${project.name}", its tasks, findings, evidence files, and reports. This cannot be undone.`}
          confirmLabel="Delete permanently"
          danger
          busy={busy}
          onConfirm={() => void deleteProject()}
          onClose={() => setConfirmDelete(false)}
        />
      ) : null}
    </div>
  );
}
