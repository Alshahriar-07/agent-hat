import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import type { ActivityEvent, AuditEvent, Finding, Project } from "../lib/types";
import { useBackend } from "../state/BackendContext";
import { useProjects } from "../state/ProjectsContext";
import { EmptyState, SeverityBadge, StatusBadge, formatTime } from "../components/states";

export function OverviewPage() {
  const navigate = useNavigate();
  const { status, info } = useBackend();
  const { projects, currentProject, loading } = useProjects();
  const [findings, setFindings] = useState<Finding[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [activity, setActivity] = useState<ActivityEvent[]>([]);
  const [providers, setProviders] = useState<{ ok: boolean; total: number; configured: boolean } | null>(null);

  const projectId = currentProject?.id ?? null;

  useEffect(() => {
    if (status !== "ready") return;
    let cancelled = false;
    async function load() {
      try {
        const data = await api.get<{ findings: Finding[] }>(
          projectId ? `/api/findings?project_id=${projectId}&limit=5` : "/api/findings?limit=5",
        );
        if (!cancelled) setFindings(data.findings);
      } catch {
        if (!cancelled) setFindings([]);
      }
      try {
        const data = await api.get<{ events: AuditEvent[] }>(
          projectId ? `/api/audit/events?project_id=${projectId}&limit=8` : "/api/audit/events?limit=8",
        );
        if (!cancelled) setAudit(data.events);
      } catch {
        if (!cancelled) setAudit([]);
      }
      if (projectId) {
        try {
          const data = await api.get<{ events: ActivityEvent[] }>(`/api/projects/${projectId}/activity?limit=6`);
          if (!cancelled) setActivity(data.events);
        } catch {
          if (!cancelled) setActivity([]);
        }
      } else if (!cancelled) {
        setActivity([]);
      }
      try {
        const data = await api.get<{ profiles: { has_credential: boolean; provider_type: string }[]; defaults: { provider_profile_id: string; model: string } }>(
          "/api/providers",
        );
        const profiles = data.profiles;
        if (!cancelled) {
          setProviders({
            total: profiles.length,
            ok: profiles.some((p) => p.has_credential || p.provider_type === "ollama" || p.provider_type === "llamafile" || p.provider_type === "llamacpp"),
            configured: Boolean(data.defaults?.provider_profile_id && data.defaults?.model),
          });
        }
      } catch {
        if (!cancelled) setProviders(null);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [status, projectId]);

  const scope = currentProject?.scope ?? null;

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Overview</h1>
          <div className="desc">Orientation for the current engagement. Dense work lives in the dedicated workspaces.</div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={() => navigate("/agent")} disabled={!currentProject}>
            Open Agent
          </button>
        </div>
      </div>

      {loading && projects.length === 0 ? (
        <div className="panel">
          <div className="panel-body">
            <div className="skeleton" style={{ width: "40%" }} />
          </div>
        </div>
      ) : !currentProject ? (
        <div className="panel">
          <EmptyState
            title="No project selected"
            action={
              <button className="btn primary" onClick={() => navigate("/projects")}>
                Create a project
              </button>
            }
          >
            Every task, observation, and finding belongs to an authorized project. Create one to begin.
          </EmptyState>
        </div>
      ) : (
        <>
          <div className="split">
            <div className="stack">
              <div className="panel">
                <div className="panel-header">
                  <span>Current project</span>
                  <div className="right">
                    <StatusBadge status={currentProject.status} />
                  </div>
                </div>
                <div className="panel-body">
                  <div className="row between" style={{ alignItems: "flex-start" }}>
                    <div>
                      <h2>{currentProject.name}</h2>
                      <div className="muted small" style={{ marginTop: 3 }}>
                        {currentProject.program || "No program name"} · updated {formatTime(currentProject.updated_at)}
                      </div>
                    </div>
                    <Link className="btn sm" to={`/projects/${currentProject.id}`}>
                      Open project
                    </Link>
                  </div>
                  {currentProject.description ? (
                    <p className="muted" style={{ margin: "10px 0 0", fontSize: 12.5 }}>
                      {currentProject.description}
                    </p>
                  ) : null}
                  <div className="divider" />
                  <div className="row wrap" style={{ gap: 18 }}>
                    <div>
                      <div className="faint small">Scope</div>
                      <div className="strong">{scope ? `v${scope.version} · ${scope.allow_rules.length} allow` : "Not defined"}</div>
                    </div>
                    <div>
                      <div className="faint small">Scope state</div>
                      <div>
                        {scope?.confirmed ? (
                          <span className="badge ok">confirmed</span>
                        ) : (
                          <span className="badge amber">needs confirmation</span>
                        )}
                      </div>
                    </div>
                    <div>
                      <div className="faint small">Findings</div>
                      <div className="strong">{currentProject.counts?.findings ?? 0}</div>
                    </div>
                    <div>
                      <div className="faint small">Evidence</div>
                      <div className="strong">{currentProject.counts?.evidence ?? 0}</div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Recent findings</span>
                  <div className="right">
                    <Link className="small" to="/findings">
                      All findings
                    </Link>
                  </div>
                </div>
                <div className="panel-body flush">
                  {findings.length === 0 ? (
                    <EmptyState title="No findings yet">Findings drafted by the agent or by you appear here.</EmptyState>
                  ) : (
                    <div className="table-wrap">
                      <table className="table">
                        <thead>
                          <tr>
                            <th>Title</th>
                            <th>Severity</th>
                            <th>Status</th>
                            <th>Updated</th>
                          </tr>
                        </thead>
                        <tbody>
                          {findings.map((finding) => (
                            <tr key={finding.id}>
                              <td className="truncate" style={{ maxWidth: 340 }}>
                                {finding.title}
                              </td>
                              <td>
                                <SeverityBadge severity={finding.severity} />
                              </td>
                              <td>
                                <StatusBadge status={finding.status} />
                              </td>
                              <td className="muted small">{formatTime(finding.updated_at)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Recent activity</span>
                </div>
                <div className="panel-body">
                  {audit.length === 0 && activity.length === 0 ? (
                    <EmptyState title="No activity yet">Audit events for projects, scope, and agent actions show up here.</EmptyState>
                  ) : (
                    <div className="stack" style={{ gap: 6 }}>
                      {audit.slice(0, 8).map((event) => (
                        <div key={event.id} className="row between small">
                          <span>
                            <span className="mono muted">{event.actor}</span> · {event.action}
                          </span>
                          <span className="faint">{formatTime(event.created_at)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="stack">
              <div className="panel">
                <div className="panel-header">
                  <span>System readiness</span>
                </div>
                <div className="panel-body">
                  <dl className="kv">
                    <dt>Backend</dt>
                    <dd>
                      {status === "ready" ? (
                        <span className="badge ok">ready</span>
                      ) : (
                        <span className="badge red">{status}</span>
                      )}
                    </dd>
                    <dt>Version</dt>
                    <dd className="mono">{info?.version ?? "-"}</dd>
                    <dt>Mode</dt>
                    <dd>{info?.dev_mode ? "Development" : "Standard"}</dd>
                    <dt>AI providers</dt>
                    <dd>
                      {providers === null ? (
                        <span className="muted">Not configured</span>
                      ) : providers.total === 0 ? (
                        <Link to="/providers">Add a provider</Link>
                      ) : (
                        <span>
                          {providers.total} saved · {providers.configured ? "default model set" : "no default model"}
                        </span>
                      )}
                    </dd>
                  </dl>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Shortcuts</span>
                </div>
                <div className="panel-body stack" style={{ gap: 8 }}>
                  <Link to="/providers">Configure AI providers</Link>
                  <Link to="/terminal">Open a terminal</Link>
                  <Link to="/recon">Review recon observations</Link>
                  <Link to="/reports">Prepare a report</Link>
                </div>
              </div>

              <div className="panel">
                <div className="panel-header">
                  <span>Projects</span>
                  <div className="right">
                    <Link className="small" to="/projects">
                      Manage
                    </Link>
                  </div>
                </div>
                <div className="panel-body stack" style={{ gap: 6 }}>
                  {projects.slice(0, 5).map((project: Project) => (
                    <button
                      key={project.id}
                      className="btn ghost sm"
                      style={{ justifyContent: "space-between", width: "100%" }}
                      onClick={() => navigate(`/projects/${project.id}`)}
                    >
                      <span className="truncate">{project.name}</span>
                      <span className="faint">{project.status === "archived" ? "archived" : formatTime(project.updated_at)}</span>
                    </button>
                  ))}
                  {projects.length === 0 ? <div className="muted small">No projects yet.</div> : null}
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
