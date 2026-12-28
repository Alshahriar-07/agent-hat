import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, downloadFile, errorMessage } from "../lib/api";
import { findingsApi } from "../lib/findings";
import type { EvidenceItem, Finding } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { Modal, ConfirmDialog } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, formatBytes, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

interface Preview {
  kind: "text" | "image" | "binary" | "missing";
  text?: string;
  data_url?: string;
  message?: string;
  truncated?: boolean;
}

interface VerifyResult {
  ok: boolean;
  status: string;
  expected_sha256: string;
  actual_sha256: string | null;
}

export function EvidencePage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [evidence, setEvidence] = useState<EvidenceItem[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [verify, setVerify] = useState<VerifyResult | null>(null);
  const [kindFilter, setKindFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [importForm, setImportForm] = useState({ path: "", notes: "", finding_id: "" });
  const [derivedOpen, setDerivedOpen] = useState(false);
  const [derivedForm, setDerivedForm] = useState({ notes: "", filename: "", text_content: "" });
  const [deleteTarget, setDeleteTarget] = useState<EvidenceItem | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ evidence: EvidenceItem[] }>(
        `/api/evidence${currentProjectId ? `?project_id=${currentProjectId}` : ""}`,
      );
      setEvidence(data.evidence);
      setError(null);
      setSelectedId((prev) => (prev && data.evidence.some((item) => item.id === prev) ? prev : null));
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

  const selected = useMemo(() => evidence.find((item) => item.id === selectedId) ?? null, [evidence, selectedId]);
  const filtered = useMemo(
    () => (kindFilter ? evidence.filter((item) => item.kind === kindFilter) : evidence),
    [evidence, kindFilter],
  );
  const findingTitle = useCallback(
    (id: string | null) => {
      if (!id) return null;
      return findings.find((finding) => finding.id === id)?.title ?? id;
    },
    [findings],
  );

  const loadPreview = useCallback(async (id: string) => {
    setVerify(null);
    setPreview(null);
    try {
      const data = await api.get<Preview>(`/api/evidence/${id}/preview`);
      setPreview(data);
    } catch (err) {
      setPreview({ kind: "missing", message: errorMessage(err) });
    }
  }, []);

  useEffect(() => {
    if (selectedId) void loadPreview(selectedId);
    else {
      setPreview(null);
      setVerify(null);
    }
  }, [selectedId, loadPreview]);

  async function uploadFile(file: File) {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    const form = new FormData();
    form.append("project_id", currentProject.id);
    form.append("file", file, file.name);
    form.append("source", "upload");
    setBusy(true);
    try {
      const created = await api.upload<EvidenceItem>("/api/evidence", form);
      toast("Evidence stored and hashed.", "success");
      await load();
      setSelectedId(created.id);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function importFile() {
    if (!currentProject) return;
    if (!importForm.path.trim()) {
      toast("Enter a file path inside the project folder.", "error");
      return;
    }
    setBusy(true);
    try {
      const created = await api.post<EvidenceItem>("/api/evidence/import", {
        project_id: currentProject.id,
        path: importForm.path.trim(),
        notes: importForm.notes,
        finding_id: importForm.finding_id || null,
        source: "import",
      });
      toast("Evidence imported from the project folder.", "success");
      setImportOpen(false);
      setImportForm({ path: "", notes: "", finding_id: "" });
      await load();
      setSelectedId(created.id);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function runVerify() {
    if (!selected) return;
    setBusy(true);
    try {
      const result = await api.get<VerifyResult>(`/api/evidence/${selected.id}/verify`);
      setVerify(result);
      toast(result.ok ? "Integrity verified." : `Integrity check failed: ${result.status}.`, result.ok ? "success" : "error");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function createDerived() {
    if (!selected) return;
    setBusy(true);
    try {
      const body: Record<string, unknown> = { notes: derivedForm.notes };
      if (derivedForm.filename.trim()) body.filename = derivedForm.filename.trim();
      if (derivedForm.text_content.trim()) body.text_content = derivedForm.text_content;
      const created = await api.post<EvidenceItem>(`/api/evidence/${selected.id}/derived`, body);
      toast("Derived evidence created with provenance.", "success");
      setDerivedOpen(false);
      setDerivedForm({ notes: "", filename: "", text_content: "" });
      await load();
      setSelectedId(created.id);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function deleteEvidence() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api.del(`/api/evidence/${deleteTarget.id}`);
      if (selectedId === deleteTarget.id) setSelectedId(null);
      setDeleteTarget(null);
      toast("Evidence deleted.", "success");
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
          <h1>Evidence</h1>
          <div className="desc">
            Evidence files are stored in the project workspace with their SHA-256 hash, source, and provenance. Derived copies
            keep a link to the original.
          </div>
        </div>
        <div className="actions">
          <button className="btn" onClick={() => setImportOpen(true)} disabled={!currentProject || busy}>
            Import project file
          </button>
          <button className="btn primary" onClick={() => fileInput.current?.click()} disabled={!currentProject || busy}>
            <Icon name="plus" size={14} /> Upload evidence
          </button>
          <input
            ref={fileInput}
            type="file"
            style={{ display: "none" }}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void uploadFile(file);
              event.target.value = "";
            }}
          />
        </div>
      </div>

      {!currentProject ? <div className="banner">Select a project in the top bar to upload or import evidence.</div> : null}

      <div className="split">
        <div className="panel">
          <div className="panel-header">
            <span>Evidence items</span>
            <div className="right">
              <select className="select" style={{ width: 130, height: 24, fontSize: 11.5 }} value={kindFilter} onChange={(event) => setKindFilter(event.target.value)} aria-label="Filter evidence kind">
                <option value="">All kinds</option>
                <option value="original">Original</option>
                <option value="derived">Derived</option>
              </select>
              <span className="badge">{filtered.length}</span>
            </div>
          </div>
          <div className="panel-body flush">
            {loading && evidence.length === 0 ? (
              <LoadingBlock />
            ) : error ? (
              <ErrorState message={error} onRetry={() => void load()} />
            ) : filtered.length === 0 ? (
              <EmptyState title={evidence.length === 0 ? "No evidence yet" : "No matching evidence"}>
                Upload a screenshot, HAR file, HTTP response, or log file. Items are hashed on arrival.
              </EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Kind</th>
                      <th>Size</th>
                      <th>SHA-256</th>
                      <th>Added</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((item) => (
                      <tr
                        key={item.id}
                        className={`clickable${selectedId === item.id ? " selected" : ""}`}
                        onClick={() => setSelectedId(item.id)}
                      >
                        <td>
                          <div className="strong truncate" style={{ maxWidth: 260 }}>{item.filename}</div>
                          <div className="faint small">
                            {item.source}
                            {item.finding_id ? ` · ${findingTitle(item.finding_id)}` : ""}
                          </div>
                        </td>
                        <td>
                          <span className={`badge ${item.kind === "derived" ? "violet" : ""}`}>{item.kind}</span>
                        </td>
                        <td className="muted small">{formatBytes(item.size)}</td>
                        <td className="mono small muted" title={item.sha256}>
                          {item.sha256.slice(0, 12)}...
                        </td>
                        <td className="muted small">{formatTime(item.created_at)}</td>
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
            <span>Evidence detail</span>
            {selected ? (
              <div className="right">
                <span className={`badge ${selected.kind === "derived" ? "violet" : ""}`}>{selected.kind}</span>
              </div>
            ) : null}
          </div>
          <div className="panel-body">
            {!selected ? (
              <div className="muted small">Select an evidence item to verify, preview, or download it.</div>
            ) : (
              <div className="stack" style={{ gap: 10 }}>
                <div className="strong" style={{ wordBreak: "break-word" }}>{selected.filename}</div>
                <dl className="kv">
                  <dt>ID</dt>
                  <dd className="mono small">{selected.id}</dd>
                  <dt>SHA-256</dt>
                  <dd className="mono small" style={{ wordBreak: "break-all" }}>{selected.sha256}</dd>
                  <dt>Size / type</dt>
                  <dd className="small">{formatBytes(selected.size)} · {selected.mime}</dd>
                  <dt>Source</dt>
                  <dd className="small">{selected.source}</dd>
                  <dt>Finding</dt>
                  <dd className="small">{findingTitle(selected.finding_id) ?? "-"}</dd>
                  {selected.derived_from ? (
                    <>
                      <dt>Derived from</dt>
                      <dd className="mono small">{selected.derived_from}</dd>
                    </>
                  ) : null}
                  {selected.notes ? (
                    <>
                      <dt>Notes</dt>
                      <dd className="small">{selected.notes}</dd>
                    </>
                  ) : null}
                  <dt>Added</dt>
                  <dd className="small">{formatTime(selected.created_at)}</dd>
                </dl>

                {verify ? (
                  <div className={`banner ${verify.ok ? "info" : "error"}`}>
                    {verify.ok ? "Verified: file hash matches the stored hash." : `Integrity check failed: ${verify.status}.`}
                  </div>
                ) : null}

                <div className="row wrap">
                  <button className="btn sm" onClick={() => void runVerify()} disabled={busy}>
                    <Icon name="shield" size={12} /> Verify integrity
                  </button>
                  <button
                    className="btn sm"
                    onClick={() =>
                      void downloadFile(`/api/evidence/${selected.id}/download`, selected.filename).catch((err) =>
                        toast(errorMessage(err), "error"),
                      )
                    }
                  >
                    <Icon name="download" size={12} /> Download
                  </button>
                  <button
                    className="btn sm"
                    onClick={() => {
                      setDerivedForm({
                        notes: "",
                        filename: "",
                        text_content: preview?.kind === "text" && !preview.truncated ? preview.text ?? "" : "",
                      });
                      setDerivedOpen(true);
                    }}
                  >
                    Create derived copy
                  </button>
                  <button className="btn sm danger" onClick={() => setDeleteTarget(selected)}>
                    Delete
                  </button>
                </div>

                <div>
                  <div className="faint small" style={{ marginBottom: 4 }}>Preview</div>
                  {!preview ? (
                    <LoadingBlock lines={2} />
                  ) : preview.kind === "text" ? (
                    <>
                      <pre className="mono" style={{ margin: 0, whiteSpace: "pre-wrap", wordBreak: "break-word", maxHeight: 320, overflow: "auto", background: "var(--bg-elevated)", padding: 8, borderRadius: 4 }}>
                        {preview.text}
                      </pre>
                      {preview.truncated ? <div className="faint small" style={{ marginTop: 3 }}>Preview truncated.</div> : null}
                    </>
                  ) : preview.kind === "image" ? (
                    <img src={preview.data_url} alt={selected.filename} style={{ maxWidth: "100%", borderRadius: 4, border: "1px solid var(--border)" }} />
                  ) : (
                    <div className="muted small">{preview.message ?? "No preview available."}</div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {importOpen ? (
        <Modal
          title="Import file from project folder"
          onClose={() => setImportOpen(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setImportOpen(false)} disabled={busy}>Cancel</button>
              <button className="btn primary" onClick={() => void importFile()} disabled={busy}>
                {busy ? "Importing..." : "Import"}
              </button>
            </>
          }
        >
          <div className="field">
            <label htmlFor="ev-path">Relative path inside the project folder</label>
            <input id="ev-path" className="input mono" value={importForm.path} onChange={(event) => setImportForm({ ...importForm, path: event.target.value })} placeholder="workspace/scan-output.txt" />
            <span className="hint">Paths outside the project folder are rejected.</span>
          </div>
          <div className="field">
            <label htmlFor="ev-finding">Link to finding (optional)</label>
            <select id="ev-finding" className="select" value={importForm.finding_id} onChange={(event) => setImportForm({ ...importForm, finding_id: event.target.value })}>
              <option value="">None</option>
              {findings.map((finding) => (
                <option key={finding.id} value={finding.id}>
                  {finding.title}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="ev-notes">Notes</label>
            <input id="ev-notes" className="input" value={importForm.notes} onChange={(event) => setImportForm({ ...importForm, notes: event.target.value })} />
          </div>
        </Modal>
      ) : null}

      {derivedOpen && selected ? (
        <Modal
          title={`Derived copy of ${selected.filename}`}
          onClose={() => setDerivedOpen(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setDerivedOpen(false)} disabled={busy}>Cancel</button>
              <button className="btn primary" onClick={() => void createDerived()} disabled={busy}>
                {busy ? "Creating..." : "Create derived evidence"}
              </button>
            </>
          }
        >
          <div className="field">
            <label htmlFor="der-note">What changed (required for the provenance trail)</label>
            <input id="der-note" className="input" value={derivedForm.notes} onChange={(event) => setDerivedForm({ ...derivedForm, notes: event.target.value })} placeholder="Redacted session cookie" />
          </div>
          <div className="field">
            <label htmlFor="der-name">New filename (optional)</label>
            <input id="der-name" className="input mono" value={derivedForm.filename} onChange={(event) => setDerivedForm({ ...derivedForm, filename: event.target.value })} placeholder="redacted-response.txt" />
          </div>
          <div className="field">
            <label htmlFor="der-text">New text content (leave empty to copy the original bytes)</label>
            <textarea id="der-text" className="textarea mono" rows={8} value={derivedForm.text_content} onChange={(event) => setDerivedForm({ ...derivedForm, text_content: event.target.value })} />
            <span className="hint">The original file is never modified. The derived copy gets its own hash and links back to this item.</span>
          </div>
        </Modal>
      ) : null}

      {deleteTarget ? (
        <ConfirmDialog
          title="Delete evidence?"
          message={`Delete "${deleteTarget.filename}" and its stored file? The audit trail keeps the record of deletion.`}
          confirmLabel="Delete evidence"
          danger
          busy={busy}
          onConfirm={() => void deleteEvidence()}
          onClose={() => setDeleteTarget(null)}
        />
      ) : null}
    </div>
  );
}
