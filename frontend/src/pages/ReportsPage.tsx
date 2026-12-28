import { useCallback, useEffect, useMemo, useState } from "react";
import { api, downloadFile, errorMessage } from "../lib/api";
import { findingsApi, FINDING_STATUS_LABELS } from "../lib/findings";
import type { Finding, ReportItem } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { Modal, ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, SeverityBadge, StatusBadge, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

export function ReportsPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState("");
  const [contentDraft, setContentDraft] = useState("");
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [generateOpen, setGenerateOpen] = useState(false);
  const [genTitle, setGenTitle] = useState("");
  const [genFindings, setGenFindings] = useState<string[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<ReportItem | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ reports: ReportItem[] }>(
        `/api/reports${currentProjectId ? `?project_id=${currentProjectId}` : ""}`,
      );
      setReports(data.reports);
      setError(null);
      setSelectedId((prev) => (prev && data.reports.some((report) => report.id === prev) ? prev : data.reports[0]?.id ?? null));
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
    if (!currentProjectId) {
      setFindings([]);
      return;
    }
    findingsApi
      .list(currentProjectId)
      .then((data) => setFindings(data.findings))
      .catch(() => setFindings([]));
  }, [currentProjectId]);

  const selected = useMemo(() => reports.find((report) => report.id === selectedId) ?? null, [reports, selectedId]);

  useEffect(() => {
    if (selected) {
      setTitleDraft(selected.title);
      setContentDraft(selected.content);
      setDirty(false);
    } else {
      setTitleDraft("");
      setContentDraft("");
      setDirty(false);
    }
  }, [selected?.id, selected]);

  function updateReportInList(updated: ReportItem) {
    setReports((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
  }

  function openGenerate() {
    setGenTitle("");
    setGenFindings(
      findings.filter((f) => !["draft", "needs_review", "not_applicable", "duplicate"].includes(f.status)).map((f) => f.id),
    );
    setGenerateOpen(true);
  }

  async function generateReport() {
    if (!currentProject) return;
    setBusy(true);
    try {
      const created = await api.post<ReportItem>("/api/reports/generate", {
        project_id: currentProject.id,
        finding_ids: genFindings.length > 0 ? genFindings : null,
        title: genTitle.trim() || null,
      });
      toast("Report draft generated.", "success");
      setGenerateOpen(false);
      await load();
      setSelectedId(created.id);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function saveEdits() {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await api.patch<ReportItem>(`/api/reports/${selected.id}`, {
        title: titleDraft,
        content: contentDraft,
      });
      updateReportInList(updated);
      setDirty(false);
      toast("Report saved. Review is reset after edits.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function setReviewed(reviewed: boolean) {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await api.post<ReportItem>(`/api/reports/${selected.id}/review`, { reviewed });
      updateReportInList(updated);
      toast(reviewed ? "Report marked as reviewed." : "Review flag cleared.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function exportReport(format: "md" | "pdf") {
    if (!selected) return;
    setBusy(true);
    try {
      await downloadFile(`/api/reports/${selected.id}/export?format=${format}`, `report.${format}`, "POST");
      toast(`Exported ${format.toUpperCase()}.`, "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function deleteReport() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api.del(`/api/reports/${deleteTarget.id}`);
      setDeleteTarget(null);
      setSelectedId(null);
      toast("Report deleted.", "success");
      await load();
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  const hasIssues = Boolean(selected && selected.issues.length > 0);
  const canExport = Boolean(selected && selected.reviewed && !hasIssues && !dirty);

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Reports</h1>
          <div className="desc">
            Draft reports from findings, edit the Markdown, mark the report reviewed, then export Markdown or PDF. Export is
            blocked until the report is reviewed and complete.
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={openGenerate} disabled={!currentProject}>
            <Icon name="plus" size={14} /> Generate report
          </button>
        </div>
      </div>

      {!currentProject ? <div className="banner">Select a project in the top bar to generate reports.</div> : null}

      <div className="split" style={{ gridTemplateColumns: "minmax(0, 280px) minmax(0, 1fr)" }}>
        <div className="panel">
          <div className="panel-header">
            <span>Reports</span>
            <div className="right">
              <button className="btn sm ghost icon-btn" onClick={() => void load()} title="Refresh">
                <Icon name="refresh" size={13} />
              </button>
            </div>
          </div>
          <div className="panel-body stack" style={{ gap: 6 }}>
            {loading && reports.length === 0 ? (
              <LoadingBlock lines={3} />
            ) : error ? (
              <ErrorState message={error} onRetry={() => void load()} />
            ) : reports.length === 0 ? (
              <EmptyState title="No reports yet">Generate a report from project findings.</EmptyState>
            ) : (
              reports.map((report) => (
                <button
                  key={report.id}
                  className="btn ghost"
                  style={{
                    display: "block",
                    textAlign: "left",
                    height: "auto",
                    padding: "8px 10px",
                    whiteSpace: "normal",
                    border: `1px solid ${report.id === selectedId ? "var(--accent-border)" : "var(--border)"}`,
                    background: report.id === selectedId ? "var(--accent-dim)" : "var(--bg-elevated)",
                  }}
                  onClick={() => setSelectedId(report.id)}
                >
                  <div className="row between" style={{ gap: 6 }}>
                    <span className="strong truncate">{report.title}</span>
                    <StatusBadge status={report.status} />
                  </div>
                  <div className="faint small" style={{ marginTop: 3 }}>
                    {report.finding_ids.length} findings · {report.reviewed ? "reviewed" : "not reviewed"} · {formatTime(report.updated_at)}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span>Report editor</span>
            {selected ? (
              <div className="right">
                {selected.reviewed ? <span className="badge ok">reviewed</span> : <span className="badge amber">needs review</span>}
              </div>
            ) : null}
          </div>
          <div className="panel-body">
            {!selected ? (
              <EmptyState title="No report selected">Generate a report or pick one from the list.</EmptyState>
            ) : (
              <div className="stack" style={{ gap: 10 }}>
                {hasIssues ? (
                  <div className="banner error">
                    <div className="strong" style={{ marginBottom: 4 }}>Validation issues block review and export:</div>
                    <ul style={{ margin: 0, paddingLeft: 18 }}>
                      {selected.issues.map((issue, index) => (
                        <li key={index}>{issue}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {dirty ? <div className="banner">You have unsaved edits. Save edits to export.</div> : null}
                {selected.status === "exported" ? (
                  <div className="banner info">This report was exported. Edit or re-review it if you change findings.</div>
                ) : null}
                <div className="field">
                  <label htmlFor="rep-title">Title</label>
                  <input
                    id="rep-title"
                    className="input"
                    value={titleDraft}
                    onChange={(event) => {
                      setTitleDraft(event.target.value);
                      setDirty(true);
                    }}
                  />
                </div>
                <div className="field">
                  <label htmlFor="rep-content">Report content (Markdown)</label>
                  <textarea
                    id="rep-content"
                    className="textarea mono"
                    rows={18}
                    value={contentDraft}
                    onChange={(event) => {
                      setContentDraft(event.target.value);
                      setDirty(true);
                    }}
                  />
                </div>
                <div className="row wrap">
                  <button className="btn primary" onClick={() => void saveEdits()} disabled={busy || !dirty}>
                    {busy ? "Working..." : "Save edits"}
                  </button>
                  {selected.reviewed ? (
                    <button className="btn" onClick={() => void setReviewed(false)} disabled={busy}>
                      Clear review
                    </button>
                  ) : (
                    <button className="btn" onClick={() => void setReviewed(true)} disabled={busy || hasIssues || dirty}>
                      <Icon name="check" size={13} /> Mark reviewed
                    </button>
                  )}
                  <button className="btn" onClick={() => void exportReport("md")} disabled={busy || !canExport}>
                    <Icon name="download" size={13} /> Export Markdown
                  </button>
                  <button className="btn" onClick={() => void exportReport("pdf")} disabled={busy || !canExport}>
                    <Icon name="download" size={13} /> Export PDF
                  </button>
                  <button className="btn danger" onClick={() => setDeleteTarget(selected)} disabled={busy}>
                    Delete
                  </button>
                </div>
                {!selected.reviewed && !hasIssues ? (
                  <div className="small muted">Mark the report reviewed to unlock export. Editing the content resets the review.</div>
                ) : null}
              </div>
            )}
          </div>
        </div>
      </div>

      {generateOpen ? (
        <Modal
          title="Generate report from findings"
          wide
          onClose={() => setGenerateOpen(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setGenerateOpen(false)} disabled={busy}>Cancel</button>
              <button className="btn primary" onClick={() => void generateReport()} disabled={busy || genFindings.length === 0}>
                {busy ? "Generating..." : "Generate draft"}
              </button>
            </>
          }
        >
          <div className="field">
            <label htmlFor="gen-title">Report title (optional)</label>
            <input id="gen-title" className="input" value={genTitle} onChange={(event) => setGenTitle(event.target.value)} placeholder={currentProject ? `${currentProject.name} - Security Research Report` : "Report title"} />
          </div>
          <div className="field">
            <label>Findings to include</label>
            {findings.length === 0 ? (
              <div className="muted small">This project has no findings yet.</div>
            ) : (
              <div className="stack" style={{ gap: 4, maxHeight: 300, overflow: "auto" }}>
                {findings.map((finding) => (
                  <label key={finding.id} className="row small" style={{ gap: 8, padding: "4px 2px", cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={genFindings.includes(finding.id)}
                      onChange={(event) =>
                        setGenFindings((prev) =>
                          event.target.checked ? [...prev, finding.id] : prev.filter((id) => id !== finding.id),
                        )
                      }
                    />
                    <SeverityBadge severity={finding.severity} />
                    <span className="grow truncate">{finding.title}</span>
                    <span className="badge">{FINDING_STATUS_LABELS[finding.status] ?? finding.status}</span>
                  </label>
                ))}
              </div>
            )}
            <span className="hint">Reports include the selected findings as they are now. Findings must be confirmed and have description, impact, and remediation before the report can be reviewed.</span>
          </div>
        </Modal>
      ) : null}

      {deleteTarget ? (
        <ConfirmDialog
          title="Delete report?"
          message={`Delete "${deleteTarget.title}"? Findings and evidence are not deleted.`}
          confirmLabel="Delete report"
          danger
          busy={busy}
          onConfirm={() => void deleteReport()}
          onClose={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  );
}
