import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../lib/api";
import type { Observation } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { Modal, ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

function scopeBadge(status: string) {
  if (status === "in_scope") return <span className="badge ok">in scope</span>;
  if (status === "out_of_scope") return <span className="badge red">out of scope</span>;
  if (status === "needs_review") return <span className="badge amber">needs review</span>;
  return <span className="badge">n/a</span>;
}

export function ReconPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [observations, setObservations] = useState<Observation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("");
  const [scopeStatus, setScopeStatus] = useState("");
  const [selected, setSelected] = useState<Observation | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Observation | null>(null);
  const [busy, setBusy] = useState(false);

  const [title, setTitle] = useState("");
  const [target, setTarget] = useState("");
  const [summary, setSummary] = useState("");
  const [dataText, setDataText] = useState("{}");
  const [formError, setFormError] = useState<string | null>(null);
  const [importText, setImportText] = useState(
    '[\n  {"title": "Example asset", "target": "app.example.com", "summary": "Seen in JS bundle"}\n]',
  );

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ observations: Observation[] }>(
        `/api/observations${currentProjectId ? `?project_id=${currentProjectId}` : ""}`,
      );
      setObservations(data.observations);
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

  useEffect(() => {
    setSelected(null);
  }, [currentProjectId]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return observations.filter((obs) => {
      if (source && obs.source !== source) return false;
      if (scopeStatus && obs.scope_status !== scopeStatus) return false;
      if (!q) return true;
      return (
        obs.title.toLowerCase().includes(q) ||
        obs.target.toLowerCase().includes(q) ||
        obs.summary.toLowerCase().includes(q)
      );
    });
  }, [observations, query, source, scopeStatus]);

  const sources = useMemo(() => Array.from(new Set(observations.map((obs) => obs.source))).sort(), [observations]);

  function resetForm() {
    setTitle("");
    setTarget("");
    setSummary("");
    setDataText("{}");
    setFormError(null);
  }

  async function addObservation() {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    if (!title.trim()) {
      setFormError("Title is required.");
      return;
    }
    let data: Record<string, unknown> = {};
    if (dataText.trim()) {
      try {
        const parsed = JSON.parse(dataText);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Data must be a JSON object.");
        data = parsed as Record<string, unknown>;
      } catch (err) {
        setFormError(`Data is not valid JSON: ${errorMessage(err)}`);
        return;
      }
    }
    setBusy(true);
    setFormError(null);
    try {
      const created = await api.post<Observation>("/api/observations", {
        project_id: currentProject.id,
        title: title.trim(),
        target: target.trim(),
        summary,
        data,
        source: "manual",
      });
      toast("Observation saved.", "success");
      setShowAdd(false);
      resetForm();
      await load();
      setSelected(created);
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function importObservations() {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    let parsed: unknown;
    try {
      parsed = JSON.parse(importText);
    } catch {
      setFormError("Import text must be valid JSON.");
      return;
    }
    if (!Array.isArray(parsed) || parsed.length === 0) {
      setFormError("Provide a non-empty JSON array of observations.");
      return;
    }
    setBusy(true);
    setFormError(null);
    try {
      const result = await api.post<{ observations: Observation[] }>("/api/observations/import", {
        project_id: currentProject.id,
        observations: parsed,
      });
      toast(`${result.observations.length} observation(s) imported.`, "success");
      setShowImport(false);
      await load();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function deleteObservation() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api.del(`/api/observations/${deleteTarget.id}`);
      if (selected?.id === deleteTarget.id) setSelected(null);
      setDeleteTarget(null);
      toast("Observation deleted.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Recon</h1>
          <div className="desc">
            Structured observations for the chosen project: agent tool results, browser notes, and manual research notes.
            Targets are labelled against the confirmed scope.
          </div>
        </div>
        <div className="actions">
          <button className="btn" onClick={() => { setShowImport(true); setFormError(null); }} disabled={!currentProject}>
            Import JSON
          </button>
          <button className="btn primary" onClick={() => { setShowAdd(true); resetForm(); }} disabled={!currentProject}>
            <Icon name="plus" size={14} /> Add observation
          </button>
        </div>
      </div>

      {!currentProject ? (
        <div className="banner">Select a project in the top bar to add or review observations.</div>
      ) : null}

      <div className="split">
        <div className="panel">
          <div className="panel-header">
            <span>Observations</span>
            <div className="right">
              <span className="badge">{filtered.length}</span>
            </div>
          </div>
          <div className="panel-body flush">
            <div className="row wrap" style={{ padding: 10, gap: 8 }}>
              <input
                className="input"
                style={{ maxWidth: 260 }}
                placeholder="Search title, target, summary..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                aria-label="Search observations"
              />
              <select className="select" style={{ width: 140 }} value={source} onChange={(event) => setSource(event.target.value)} aria-label="Filter by source">
                <option value="">All sources</option>
                {sources.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
              <select className="select" style={{ width: 160 }} value={scopeStatus} onChange={(event) => setScopeStatus(event.target.value)} aria-label="Filter by scope status">
                <option value="">All scope states</option>
                <option value="in_scope">In scope</option>
                <option value="out_of_scope">Out of scope</option>
                <option value="needs_review">Needs review</option>
                <option value="not_applicable">Not applicable</option>
              </select>
              <button className="btn sm ghost" onClick={() => void load()} title="Refresh">
                <Icon name="refresh" size={13} />
              </button>
            </div>
            {loading && observations.length === 0 ? (
              <LoadingBlock />
            ) : error ? (
              <ErrorState message={error} onRetry={() => void load()} />
            ) : filtered.length === 0 ? (
              <EmptyState title={observations.length === 0 ? "No observations yet" : "No matching observations"}>
                {observations.length === 0
                  ? "Run an agent task or add an observation manually."
                  : "Change the search or filters."}
              </EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Target</th>
                      <th>Source</th>
                      <th>Scope</th>
                      <th>Observed</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((obs) => (
                      <tr
                        key={obs.id}
                        className={`clickable${selected?.id === obs.id ? " selected" : ""}`}
                        onClick={() => setSelected(obs)}
                      >
                        <td>
                          <div className="strong">{obs.title}</div>
                          {obs.summary ? (
                            <div className="muted small truncate" style={{ maxWidth: 360 }}>
                              {obs.summary}
                            </div>
                          ) : null}
                        </td>
                        <td className="mono small muted truncate" style={{ maxWidth: 220 }}>
                          {obs.target || "-"}
                        </td>
                        <td>
                          <span className="badge">{obs.source}</span>
                        </td>
                        <td>{scopeBadge(obs.scope_status)}</td>
                        <td className="muted small">{formatTime(obs.observed_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">Observation detail</div>
          <div className="panel-body">
            {!selected ? (
              <div className="muted small">Select an observation to view its data.</div>
            ) : (
              <div className="stack" style={{ gap: 10 }}>
                <div>
                  <div className="strong" style={{ fontSize: 14 }}>{selected.title}</div>
                  <div className="row wrap" style={{ gap: 6, marginTop: 6 }}>
                    {scopeBadge(selected.scope_status)}
                    <span className="badge">{selected.source}</span>
                    {selected.task_id ? <span className="badge accent">agent task</span> : null}
                  </div>
                </div>
                <dl className="kv">
                  <dt>Target</dt>
                  <dd className="mono">{selected.target || "-"}</dd>
                  <dt>Observed</dt>
                  <dd>{formatTime(selected.observed_at)}</dd>
                </dl>
                {selected.summary ? (
                  <div>
                    <div className="faint small">Summary</div>
                    <div className="small" style={{ whiteSpace: "pre-wrap", marginTop: 3 }}>{selected.summary}</div>
                  </div>
                ) : null}
                <div>
                  <div className="faint small">Data</div>
                  <pre className="mono" style={{ margin: "4px 0 0", whiteSpace: "pre-wrap", maxHeight: 260, overflow: "auto", background: "var(--bg-elevated)", padding: 8, borderRadius: 4 }}>
                    {JSON.stringify(selected.data, null, 2)}
                  </pre>
                </div>
                <div>
                  <button className="btn sm danger" onClick={() => setDeleteTarget(selected)}>
                    Delete observation
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {showAdd ? (
        <Modal
          title="Add observation"
          onClose={() => setShowAdd(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setShowAdd(false)} disabled={busy}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void addObservation()} disabled={busy}>
                {busy ? "Saving..." : "Save observation"}
              </button>
            </>
          }
        >
          {formError ? <div className="banner error" style={{ marginBottom: 10 }}>{formError}</div> : null}
          <div className="field">
            <label htmlFor="obs-title">Title</label>
            <input id="obs-title" className="input" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Login endpoints discovered" autoFocus />
          </div>
          <div className="field">
            <label htmlFor="obs-target">Target (optional)</label>
            <input id="obs-target" className="input mono" value={target} onChange={(event) => setTarget(event.target.value)} placeholder="app.example.com" />
            <span className="hint">Labelled immediately against the confirmed scope.</span>
          </div>
          <div className="field">
            <label htmlFor="obs-summary">Summary</label>
            <textarea id="obs-summary" className="textarea" rows={3} value={summary} onChange={(event) => setSummary(event.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="obs-data">Data (JSON object)</label>
            <textarea id="obs-data" className="textarea mono" rows={4} value={dataText} onChange={(event) => setDataText(event.target.value)} />
          </div>
        </Modal>
      ) : null}

      {showImport ? (
        <Modal
          title="Import observations"
          wide
          onClose={() => setShowImport(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setShowImport(false)} disabled={busy}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void importObservations()} disabled={busy}>
                {busy ? "Importing..." : "Import"}
              </button>
            </>
          }
        >
          {formError ? <div className="banner error" style={{ marginBottom: 10 }}>{formError}</div> : null}
          <div className="field">
            <label htmlFor="obs-import">JSON array of observations</label>
            <textarea
              id="obs-import"
              className="textarea mono"
              rows={12}
              value={importText}
              onChange={(event) => setImportText(event.target.value)}
            />
            <span className="hint">Each item needs a title. Optional: target, summary, source, data (object).</span>
          </div>
        </Modal>
      ) : null}

      {deleteTarget ? (
        <ConfirmDialog
          title="Delete observation?"
          message={`Delete "${deleteTarget.title}"? This cannot be undone.`}
          confirmLabel="Delete"
          danger
          busy={busy}
          onConfirm={() => void deleteObservation()}
          onClose={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  );
}
