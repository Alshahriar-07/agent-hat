import { useCallback, useEffect, useMemo, useState } from "react";
import { errorMessage } from "../lib/api";
import {
  CONFIDENCES,
  FINDING_STATUSES,
  FINDING_STATUS_LABELS,
  SEVERITIES,
  findingsApi,
} from "../lib/findings";
import type { Finding } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { Modal, ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, SeverityBadge, StatusBadge, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

interface FindingDraft {
  title: string;
  category: string;
  severity: string;
  confidence: string;
  status: string;
  asset: string;
  description: string;
  impact: string;
  remediation: string;
  refsText: string;
}

function toDraft(finding: Finding): FindingDraft {
  return {
    title: finding.title,
    category: finding.category,
    severity: finding.severity,
    confidence: finding.confidence,
    status: finding.status,
    asset: finding.asset,
    description: finding.description,
    impact: finding.impact,
    remediation: finding.remediation,
    refsText: (finding.refs ?? []).join("\n"),
  };
}

export function FindingsPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<FindingDraft | null>(null);
  const [saving, setSaving] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Finding | null>(null);
  const [newFinding, setNewFinding] = useState({ title: "", severity: "medium", confidence: "medium", asset: "", category: "" });
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await findingsApi.list(currentProjectId);
      setFindings(data.findings);
      setError(null);
      setSelectedId((prev) => (prev && data.findings.some((f) => f.id === prev) ? prev : null));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [currentProjectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const selected = useMemo(() => findings.find((item) => item.id === selectedId) ?? null, [findings, selectedId]);

  useEffect(() => {
    setDraft(selected ? toDraft(selected) : null);
  }, [selected]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return findings.filter((finding) => {
      if (severity && finding.severity !== severity) return false;
      if (status && finding.status !== status) return false;
      if (!q) return true;
      return (
        finding.title.toLowerCase().includes(q) ||
        finding.asset.toLowerCase().includes(q) ||
        finding.category.toLowerCase().includes(q)
      );
    });
  }, [findings, query, severity, status]);

  async function createFinding() {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    if (!newFinding.title.trim()) {
      setFormError("Title is required.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const created = await findingsApi.create({
        project_id: currentProject.id,
        title: newFinding.title.trim(),
        severity: newFinding.severity,
        confidence: newFinding.confidence,
        asset: newFinding.asset.trim(),
        category: newFinding.category.trim(),
      });
      toast("Finding created as draft.", "success");
      setShowCreate(false);
      setNewFinding({ title: "", severity: "medium", confidence: "medium", asset: "", category: "" });
      await load();
      setSelectedId(created.id);
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function saveFinding() {
    if (!selected || !draft) return;
    if (!draft.title.trim()) {
      toast("Title is required.", "error");
      return;
    }
    setSaving(true);
    try {
      const updated = await findingsApi.update(selected.id, {
        title: draft.title.trim(),
        category: draft.category,
        severity: draft.severity,
        confidence: draft.confidence,
        status: draft.status,
        asset: draft.asset,
        description: draft.description,
        impact: draft.impact,
        remediation: draft.remediation,
        refs: draft.refsText
          .split("\n")
          .map((line) => line.trim())
          .filter(Boolean),
      });
      setFindings((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      toast("Finding saved.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  async function confirmFinding() {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await findingsApi.update(selected.id, { status: "confirmed" });
      setFindings((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      toast("Finding confirmed by user.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  async function deleteFinding() {
    if (!deleteTarget) return;
    setSaving(true);
    try {
      await findingsApi.remove(deleteTarget.id);
      if (selectedId === deleteTarget.id) setSelectedId(null);
      setDeleteTarget(null);
      toast("Finding deleted.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Findings</h1>
          <div className="desc">
            Triage findings and review them before reporting. Agent-created findings start as drafts; only you can set
            "Confirmed by User".
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={() => { setShowCreate(true); setFormError(null); }} disabled={!currentProject}>
            <Icon name="plus" size={14} /> New finding
          </button>
        </div>
      </div>

      {!currentProject ? <div className="banner">Select a project in the top bar to create findings.</div> : null}

      <div className="split">
        <div className="panel">
          <div className="panel-header">
            <span>Findings</span>
            <div className="right">
              <span className="badge">{filtered.length}</span>
            </div>
          </div>
          <div className="panel-body flush">
            <div className="row wrap" style={{ padding: 10, gap: 8 }}>
              <input
                className="input"
                style={{ maxWidth: 240 }}
                placeholder="Search title, asset, category..."
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                aria-label="Search findings"
              />
              <select className="select" style={{ width: 130 }} value={severity} onChange={(event) => setSeverity(event.target.value)} aria-label="Filter by severity">
                <option value="">All severities</option>
                {SEVERITIES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
              <select className="select" style={{ width: 170 }} value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter by status">
                <option value="">All statuses</option>
                {FINDING_STATUSES.map((item) => (
                  <option key={item} value={item}>
                    {FINDING_STATUS_LABELS[item]}
                  </option>
                ))}
              </select>
              <button className="btn sm ghost" onClick={() => void load()} title="Refresh">
                <Icon name="refresh" size={13} />
              </button>
            </div>
            {loading && findings.length === 0 ? (
              <LoadingBlock />
            ) : error ? (
              <ErrorState message={error} onRetry={() => void load()} />
            ) : filtered.length === 0 ? (
              <EmptyState title={findings.length === 0 ? "No findings yet" : "No matching findings"}>
                {findings.length === 0
                  ? "Agent drafts and manual findings appear here."
                  : "Change the search or filters."}
              </EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Severity</th>
                      <th>Confidence</th>
                      <th>Status</th>
                      <th>Asset</th>
                      <th>Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((finding) => (
                      <tr
                        key={finding.id}
                        className={`clickable${selectedId === finding.id ? " selected" : ""}`}
                        onClick={() => setSelectedId(finding.id)}
                      >
                        <td>
                          <div className="strong">{finding.title}</div>
                          {finding.category ? <div className="faint small">{finding.category}</div> : null}
                        </td>
                        <td>
                          <SeverityBadge severity={finding.severity} />
                        </td>
                        <td className="muted small">{finding.confidence}</td>
                        <td>
                          <span className={`badge ${finding.status === "confirmed" ? "ok" : finding.status === "draft" ? "amber" : ""}`}>
                            {FINDING_STATUS_LABELS[finding.status] ?? finding.status}
                          </span>
                        </td>
                        <td className="mono small muted truncate" style={{ maxWidth: 180 }}>
                          {finding.asset || "-"}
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
            <span>Finding review</span>
            {selected ? (
              <div className="right">
                <StatusBadge status={selected.status} />
              </div>
            ) : null}
          </div>
          <div className="panel-body">
            {!selected || !draft ? (
              <div className="muted small">Select a finding to review or edit it.</div>
            ) : (
              <div className="stack" style={{ gap: 10 }}>
                {selected.status === "draft" || selected.status === "needs_review" ? (
                  <div className="banner" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span className="grow">This finding is not confirmed. Review the details first.</span>
                    <button className="btn sm primary" onClick={() => void confirmFinding()} disabled={saving}>
                      Confirm by user
                    </button>
                  </div>
                ) : null}
                <div className="field">
                  <label htmlFor="f-title">Title</label>
                  <input id="f-title" className="input" value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} />
                </div>
                <div className="row">
                  <div className="field grow">
                    <label htmlFor="f-severity">Severity</label>
                    <select id="f-severity" className="select" value={draft.severity} onChange={(event) => setDraft({ ...draft, severity: event.target.value })}>
                      {SEVERITIES.map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field grow">
                    <label htmlFor="f-confidence">Confidence</label>
                    <select id="f-confidence" className="select" value={draft.confidence} onChange={(event) => setDraft({ ...draft, confidence: event.target.value })}>
                      {CONFIDENCES.map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="row">
                  <div className="field grow">
                    <label htmlFor="f-status">Status</label>
                    <select id="f-status" className="select" value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value })}>
                      {FINDING_STATUSES.map((item) => (
                        <option key={item} value={item}>
                          {FINDING_STATUS_LABELS[item]}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field grow">
                    <label htmlFor="f-category">Category</label>
                    <input id="f-category" className="input" value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })} placeholder="Headers, Access Control..." />
                  </div>
                </div>
                <div className="field">
                  <label htmlFor="f-asset">Asset</label>
                  <input id="f-asset" className="input mono" value={draft.asset} onChange={(event) => setDraft({ ...draft, asset: event.target.value })} placeholder="app.example.com" />
                </div>
                <div className="field">
                  <label htmlFor="f-desc">Description</label>
                  <textarea id="f-desc" className="textarea" rows={3} value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} />
                </div>
                <div className="field">
                  <label htmlFor="f-impact">Impact</label>
                  <textarea id="f-impact" className="textarea" rows={2} value={draft.impact} onChange={(event) => setDraft({ ...draft, impact: event.target.value })} />
                </div>
                <div className="field">
                  <label htmlFor="f-remediation">Remediation</label>
                  <textarea id="f-remediation" className="textarea" rows={2} value={draft.remediation} onChange={(event) => setDraft({ ...draft, remediation: event.target.value })} />
                </div>
                <div className="field">
                  <label htmlFor="f-refs">References (one per line)</label>
                  <textarea id="f-refs" className="textarea mono" rows={2} value={draft.refsText} onChange={(event) => setDraft({ ...draft, refsText: event.target.value })} placeholder="https://owasp.org/..." />
                </div>
                {selected.observation_ids.length > 0 ? (
                  <div className="small muted">Linked observations: <span className="mono">{selected.observation_ids.join(", ")}</span></div>
                ) : null}
                <div className="row wrap">
                  <button className="btn primary" onClick={() => void saveFinding()} disabled={saving}>
                    {saving ? "Saving..." : "Save finding"}
                  </button>
                  <button className="btn danger" onClick={() => setDeleteTarget(selected)} disabled={saving}>
                    Delete
                  </button>
                  <span className="faint small">Task: {selected.task_id ?? "manual"}</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {showCreate ? (
        <Modal
          title="New finding"
          onClose={() => setShowCreate(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setShowCreate(false)} disabled={saving}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void createFinding()} disabled={saving}>
                {saving ? "Creating..." : "Create draft"}
              </button>
            </>
          }
        >
          {formError ? <div className="banner error" style={{ marginBottom: 10 }}>{formError}</div> : null}
          <div className="field">
            <label htmlFor="nf-title">Title</label>
            <input id="nf-title" className="input" value={newFinding.title} onChange={(event) => setNewFinding({ ...newFinding, title: event.target.value })} autoFocus />
          </div>
          <div className="row">
            <div className="field grow">
              <label htmlFor="nf-sev">Severity</label>
              <select id="nf-sev" className="select" value={newFinding.severity} onChange={(event) => setNewFinding({ ...newFinding, severity: event.target.value })}>
                {SEVERITIES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div className="field grow">
              <label htmlFor="nf-conf">Confidence</label>
              <select id="nf-conf" className="select" value={newFinding.confidence} onChange={(event) => setNewFinding({ ...newFinding, confidence: event.target.value })}>
                {CONFIDENCES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="nf-asset">Asset</label>
            <input id="nf-asset" className="input mono" value={newFinding.asset} onChange={(event) => setNewFinding({ ...newFinding, asset: event.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="nf-cat">Category</label>
            <input id="nf-cat" className="input" value={newFinding.category} onChange={(event) => setNewFinding({ ...newFinding, category: event.target.value })} />
          </div>
          <div className="small muted">New findings always start as drafts. Fill in description, impact, and remediation in the review panel.</div>
        </Modal>
      ) : null}

      {deleteTarget ? (
        <ConfirmDialog
          title="Delete finding?"
          message={`Delete "${deleteTarget.title}"? This cannot be undone.`}
          confirmLabel="Delete"
          danger
          busy={saving}
          onConfirm={() => void deleteFinding()}
          onClose={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  );
}
