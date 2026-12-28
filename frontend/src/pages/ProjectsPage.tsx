import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage } from "../lib/api";
import type { Project } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { Modal } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, StatusBadge, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

export function ProjectsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { projects, loading, error, refresh } = useProjects();
  const [query, setQuery] = useState("");
  const [view, setView] = useState<"list" | "cards">("list");
  const [showArchived, setShowArchived] = useState(true);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [program, setProgram] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return projects.filter((project) => {
      if (!showArchived && project.status === "archived") return false;
      if (!q) return true;
      return (
        project.name.toLowerCase().includes(q) ||
        project.program.toLowerCase().includes(q) ||
        project.description.toLowerCase().includes(q)
      );
    });
  }, [projects, query, showArchived]);

  async function createProject() {
    if (!name.trim()) {
      setFormError("Project name is required.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const created = await api.post<Project>("/api/projects", { name, program, description });
      await refresh();
      setCreating(false);
      setName("");
      setProgram("");
      setDescription("");
      toast("Project created.", "success");
      navigate(`/projects/${created.id}`);
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Projects</h1>
          <div className="desc">Each project holds one engagement: authorization scope, notes, tasks, findings, evidence, and reports.</div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={() => setCreating(true)}>
            <Icon name="plus" size={14} /> New project
          </button>
        </div>
      </div>

      <div className="row wrap">
        <div className="grow" style={{ maxWidth: 360, position: "relative" }}>
          <input
            className="input"
            placeholder="Search projects..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="Search projects"
          />
        </div>
        <label className="row small muted" style={{ gap: 6 }}>
          <input type="checkbox" checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} />
          Show archived
        </label>
        <div className="topbar-spacer" />
        <div className="row" style={{ gap: 2 }}>
          <button className={`btn sm${view === "list" ? " primary" : ""}`} onClick={() => setView("list")}>
            List
          </button>
          <button className={`btn sm${view === "cards" ? " primary" : ""}`} onClick={() => setView("cards")}>
            Cards
          </button>
        </div>
      </div>

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void refresh()} />
        </div>
      ) : loading && projects.length === 0 ? (
        <div className="panel">
          <LoadingBlock />
        </div>
      ) : filtered.length === 0 ? (
        <div className="panel">
          <EmptyState
            title={projects.length === 0 ? "No projects yet" : "No matching projects"}
            action={
              projects.length === 0 ? (
                <button className="btn primary" onClick={() => setCreating(true)}>
                  Create your first project
                </button>
              ) : undefined
            }
          >
            {projects.length === 0
              ? "Start with the program details and the assets you are explicitly authorized to test."
              : "Adjust the search or filters."}
          </EmptyState>
        </div>
      ) : view === "list" ? (
        <div className="panel">
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Program</th>
                  <th>Scope</th>
                  <th>Status</th>
                  <th>Findings</th>
                  <th>Last activity</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((project) => (
                  <tr key={project.id} className="clickable" onClick={() => navigate(`/projects/${project.id}`)}>
                    <td>
                      <div className="strong">{project.name}</div>
                      {project.description ? (
                        <div className="muted small truncate" style={{ maxWidth: 420 }}>
                          {project.description}
                        </div>
                      ) : null}
                    </td>
                    <td className="muted">{project.program || "-"}</td>
                    <td>
                      {project.scope ? (
                        project.scope.confirmed ? (
                          <span className="badge ok">v{project.scope.version} confirmed</span>
                        ) : (
                          <span className="badge amber">v{project.scope.version} unconfirmed</span>
                        )
                      ) : (
                        <span className="badge">not set</span>
                      )}
                    </td>
                    <td>
                      <StatusBadge status={project.status} />
                    </td>
                    <td className="mono">{project.counts?.findings ?? 0}</td>
                    <td className="muted small">{formatTime(project.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="grid cols-3">
          {filtered.map((project) => (
            <button
              key={project.id}
              className="panel"
              style={{ textAlign: "left", cursor: "pointer", padding: 14, display: "flex", flexDirection: "column", gap: 8 }}
              onClick={() => navigate(`/projects/${project.id}`)}
            >
              <div className="row between">
                <span className="strong truncate">{project.name}</span>
                <StatusBadge status={project.status} />
              </div>
              <div className="muted small truncate">{project.program || "No program"}</div>
              <div className="row wrap" style={{ gap: 6 }}>
                {project.scope?.confirmed ? (
                  <span className="badge ok">scope confirmed</span>
                ) : (
                  <span className="badge amber">scope open</span>
                )}
                <span className="badge">{project.counts?.tasks ?? 0} tasks</span>
                <span className="badge">{project.counts?.findings ?? 0} findings</span>
              </div>
              <div className="faint small">Updated {formatTime(project.updated_at)}</div>
            </button>
          ))}
        </div>
      )}

      {creating ? (
        <Modal
          title="New project"
          onClose={() => setCreating(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setCreating(false)} disabled={saving}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void createProject()} disabled={saving}>
                {saving ? "Creating..." : "Create project"}
              </button>
            </>
          }
        >
          {formError ? <div className="banner error" style={{ marginBottom: 10 }}>{formError}</div> : null}
          <div className="field">
            <label htmlFor="project-name">Project name</label>
            <input
              id="project-name"
              className="input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Acme Bounty Program"
              autoFocus
            />
          </div>
          <div className="field">
            <label htmlFor="project-program">Program / engagement</label>
            <input
              id="project-program"
              className="input"
              value={program}
              onChange={(event) => setProgram(event.target.value)}
              placeholder="Acme HackerOne program"
            />
          </div>
          <div className="field">
            <label htmlFor="project-desc">Description</label>
            <textarea
              id="project-desc"
              className="textarea"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Goals, rules of engagement, reporting notes..."
            />
          </div>
          <div className="small muted">
            You will define and confirm the authorized scope on the project page before the agent can act.
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
