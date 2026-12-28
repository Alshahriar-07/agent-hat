import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api";
import type { ToolInfo } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { EmptyState, ErrorState, LoadingBlock } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

function RiskBadge({ risk }: { risk: string }) {
  const tone = risk === "elevated" ? "amber" : risk === "destructive" ? "red" : "green";
  return <span className={`badge ${tone}`}>{risk}</span>;
}

export function ToolsPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [builtin, setBuiltin] = useState<ToolInfo[]>([]);
  const [external, setExternal] = useState<ToolInfo[]>([]);
  const [enabled, setEnabled] = useState<Set<string>>(new Set());
  const [dirty, setDirty] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ tools: ToolInfo[]; external: ToolInfo[] }>("/api/tools");
      setBuiltin(data.tools);
      setExternal(data.external);
      if (currentProjectId) {
        const projectTools = await api.get<{ enabled: string[] }>(`/api/projects/${currentProjectId}/tools`);
        setEnabled(new Set(projectTools.enabled));
      } else {
        setEnabled(new Set());
      }
      setDirty(false);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [currentProjectId]);

  useEffect(() => {
    void load();
  }, [load]);

  function toggle(name: string) {
    setEnabled((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
    setDirty(true);
  }

  async function save() {
    if (!currentProject) return;
    setBusy(true);
    try {
      const result = await api.put<{ enabled: string[] }>(`/api/projects/${currentProject.id}/tools`, {
        enabled: Array.from(enabled),
      });
      setEnabled(new Set(result.enabled));
      setDirty(false);
      toast("Project tool enablement saved.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function checkHealth(name: string) {
    try {
      const result = await api.get<{ ok: boolean; detail: string; version?: string | null }>(`/api/tools/${name}/health`);
      toast(result.ok ? `${name}: ${result.detail}` : `${name}: ${result.detail}`, result.ok ? "success" : "error");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  }

  const renderRow = (tool: ToolInfo) => (
    <tr key={tool.name}>
      <td>
        <div className="row" style={{ gap: 6 }}>
          <input
            type="checkbox"
            checked={currentProject ? enabled.has(tool.name) : false}
            onChange={() => toggle(tool.name)}
            disabled={!currentProject}
            aria-label={`Enable ${tool.name}`}
          />
          <span className="strong mono">{tool.name}</span>
        </div>
      </td>
      <td className="small muted" style={{ maxWidth: 340 }}>{tool.description}</td>
      <td>
        <RiskBadge risk={tool.risk_class} />
      </td>
      <td>
        {tool.requires_approval ? <span className="badge amber">approval</span> : <span className="badge">automatic</span>}
      </td>
      <td>
        {tool.is_builtin ? (
          <span className="badge ok">built-in</span>
        ) : tool.installed ? (
          <span className="badge ok" title={tool.path ?? ""}>installed</span>
        ) : (
          <span className="badge red">not found</span>
        )}
      </td>
      <td>
        <button className="btn sm" onClick={() => void checkHealth(tool.name)}>
          Check
        </button>
      </td>
    </tr>
  );

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Tools</h1>
          <div className="desc">
            The tool catalogue and per-project enablement. Built-in tools run inside the policy gate. External tools are only
            detected, never run automatically, and every run needs your approval.
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={() => void save()} disabled={!currentProject || !dirty || busy}>
            {busy ? "Saving..." : dirty ? "Save enablement" : "Saved"}
          </button>
        </div>
      </div>

      {!currentProject ? (
        <div className="banner">Select a project in the top bar to enable or disable tools for that project.</div>
      ) : (
        <div className="banner info">
          Editing enablement for <span className="strong">{currentProject.name}</span>
          {dirty ? " · unsaved changes" : ""}
        </div>
      )}

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : loading && builtin.length === 0 ? (
        <div className="panel">
          <LoadingBlock lines={5} />
        </div>
      ) : (
        <>
          <div className="panel">
            <div className="panel-header">
              <span>Built-in tools</span>
              <div className="right faint small">run inside the backend policy gate</div>
            </div>
            <div className="panel-body flush">
              {builtin.length === 0 ? (
                <EmptyState title="No built-in tools" />
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Enabled</th>
                        <th>Tool</th>
                        <th>Risk</th>
                        <th>Gate</th>
                        <th>Status</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>{builtin.map(renderRow)}</tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span>External tools</span>
              <div className="right faint small">detected on PATH · never auto-installed</div>
            </div>
            <div className="panel-body flush">
              {external.length === 0 ? (
                <EmptyState title="No external tools defined" />
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Enabled</th>
                        <th>Tool</th>
                        <th>Risk</th>
                        <th>Gate</th>
                        <th>Status</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>{external.map(renderRow)}</tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">Policy rules that never change here</div>
            <div className="panel-body small muted stack" style={{ gap: 6 }}>
              <div>
                <Icon name="shield" size={12} /> Every target is checked against the project's confirmed scope before any tool
                runs. Out-of-scope and excluded targets are denied and audited.
              </div>
              <div>
                <Icon name="shield" size={12} /> External tool commands are fixed templates with no free-form arguments. Each run
                stops for explicit user approval.
              </div>
              <div>
                <Icon name="shield" size={12} /> Destructive tools are denied by the policy engine and are never offered to the
                model.
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
