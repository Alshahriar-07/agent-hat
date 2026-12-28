import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../lib/api";
import type { BrowserSessionInfo } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { BrowserView } from "../components/BrowserView";
import { Modal } from "../components/Modal";
import { EmptyState, ErrorState, LoadingBlock, formatTime } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

interface HistoryItem {
  id: string;
  url: string;
  title: string;
  visited_at: string;
}

function normalizeInput(raw: string): string {
  const value = raw.trim();
  if (!value) return "about:blank";
  if (value === "about:blank") return value;
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(value)) return value;
  return `https://${value}`;
}

async function openExternal(url: string) {
  try {
    const opener = await import("@tauri-apps/plugin-opener");
    await opener.openUrl(url);
  } catch {
    window.open(url, "_blank", "noopener,noreferrer");
  }
}

export function BrowserPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [sessions, setSessions] = useState<BrowserSessionInfo[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [urlInput, setUrlInput] = useState("about:blank");
  const [frameUrl, setFrameUrl] = useState("about:blank");
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [showSave, setShowSave] = useState(false);
  const [obsForm, setObsForm] = useState({ title: "", summary: "" });
  const [savingObs, setSavingObs] = useState(false);
  const autoCreated = useRef<string | null>(null);

  const activeSession = sessions.find((session) => session.id === activeId) ?? null;

  const loadHistory = useCallback(async (sessionId: string) => {
    try {
      const data = await api.get<{ history: HistoryItem[] }>(`/api/browser/sessions/${sessionId}/history`);
      setHistory(data.history);
    } catch {
      setHistory([]);
    }
  }, []);

  const load = useCallback(async () => {
    if (!currentProjectId) {
      setSessions([]);
      setActiveId(null);
      setHistory([]);
      return;
    }
    setLoading(true);
    try {
      const data = await api.get<{ sessions: BrowserSessionInfo[] }>(
        `/api/browser/sessions?project_id=${currentProjectId}`,
      );
      setSessions(data.sessions);
      setError(null);
      setActiveId((prev) => (prev && data.sessions.some((s) => s.id === prev) ? prev : data.sessions[0]?.id ?? null));
      if (data.sessions.length === 0 && autoCreated.current !== currentProjectId) {
        autoCreated.current = currentProjectId;
        const created = await api.post<BrowserSessionInfo>("/api/browser/sessions", { project_id: currentProjectId });
        setSessions([created]);
        setActiveId(created.id);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [currentProjectId]);

  useEffect(() => {
    autoCreated.current = null;
    void load();
  }, [load]);

  useEffect(() => {
    if (!activeSession) {
      setUrlInput("about:blank");
      setFrameUrl("about:blank");
      setHistory([]);
      return;
    }
    setUrlInput(activeSession.url || "about:blank");
    setFrameUrl(activeSession.url && activeSession.status === "open" ? activeSession.url : "about:blank");
    void loadHistory(activeSession.id);
  }, [activeSession?.id, activeSession?.status, loadHistory]);

  async function createSession() {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    setBusy(true);
    try {
      const created = await api.post<BrowserSessionInfo>("/api/browser/sessions", { project_id: currentProject.id });
      setSessions((prev) => [created, ...prev]);
      setActiveId(created.id);
      toast("Browser tab opened.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function navigate(raw?: string) {
    if (!activeSession) {
      toast("Open a browser tab first.", "error");
      return;
    }
    if (activeSession.status !== "open") {
      toast("This browser tab is closed.", "error");
      return;
    }
    const url = normalizeInput(raw ?? urlInput);
    if (url !== "about:blank" && !/^https?:\/\//i.test(url)) {
      toast("Only http:// and https:// URLs can be opened.", "error");
      return;
    }
    setBusy(true);
    try {
      await api.post(`/api/browser/sessions/${activeSession.id}/history`, { url, title: "" });
      setUrlInput(url);
      setFrameUrl(url);
      setReloadKey((key) => key + 1);
      const data = await api.get<{ sessions: BrowserSessionInfo[] }>(
        `/api/browser/sessions?project_id=${currentProjectId}`,
      );
      setSessions(data.sessions);
      await loadHistory(activeSession.id);
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function closeSession(id: string) {
    try {
      await api.post(`/api/browser/sessions/${id}/close`);
      setSessions((prev) => prev.map((session) => (session.id === id ? { ...session, status: "closed" } : session)));
      toast("Browser tab closed. Its history stays in the audit trail.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  }

  async function saveObservation() {
    if (!activeSession) return;
    setSavingObs(true);
    try {
      const created = await api.post<{ id: string; scope_status: string }>(
        `/api/browser/sessions/${activeSession.id}/save-observation`,
        {
          title: obsForm.title.trim() || null,
          summary: obsForm.summary,
        },
      );
      toast(`Observation saved (${created.scope_status.replace(/_/g, " ")}).`, "success");
      setShowSave(false);
      setObsForm({ title: "", summary: "" });
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSavingObs(false);
    }
  }

  const isOpen = activeSession?.status === "open";

  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>Browser</h1>
          <div className="desc">
            Project-bound research browser with saved history and one-click observation capture. Pages use an embedded
            sandboxed frame; external opening is available for sites that block embedding.
          </div>
        </div>
        <div className="actions">
          <button className="btn" onClick={() => setShowSave(true)} disabled={!activeSession || busy}>
            Save observation
          </button>
          <button className="btn primary" onClick={() => void createSession()} disabled={!currentProject || busy}>
            <Icon name="plus" size={14} /> New tab
          </button>
        </div>
      </div>

      {!currentProject ? <div className="banner">Select a project in the top bar to use the research browser.</div> : null}

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : loading && sessions.length === 0 ? (
        <div className="panel">
          <LoadingBlock lines={4} />
        </div>
      ) : (
        <div className="split" style={{ gridTemplateColumns: "minmax(0, 1fr) 280px" }}>
          <div className="panel" style={{ display: "flex", flexDirection: "column", minHeight: 520 }}>
            <div className="row wrap" style={{ padding: 8, borderBottom: "1px solid var(--border)", gap: 6 }}>
              {sessions.length === 0 ? (
                <span className="muted small">No browser tabs.</span>
              ) : (
                sessions.map((session) => (
                  <div
                    key={session.id}
                    className="row"
                    style={{
                      gap: 4,
                      padding: "3px 4px 3px 10px",
                      borderRadius: 4,
                      border: `1px solid ${session.id === activeId ? "var(--accent-border)" : "var(--border)"}`,
                      background: session.id === activeId ? "var(--accent-dim)" : "var(--bg-elevated)",
                      fontSize: 12,
                      maxWidth: 220,
                    }}
                  >
                    <button
                      className="btn ghost sm truncate"
                      style={{ padding: 0, height: "auto", border: "none", maxWidth: 150 }}
                      onClick={() => setActiveId(session.id)}
                    >
                      {session.title || session.url.replace(/^https?:\/\//, "").slice(0, 30) || "New tab"}
                    </button>
                    {session.status === "closed" ? <span className="badge">closed</span> : null}
                    {session.status === "open" ? (
                      <button
                        className="btn ghost icon-btn"
                        style={{ width: 20, height: 20 }}
                        onClick={() => void closeSession(session.id)}
                        aria-label="Close browser tab"
                      >
                        <Icon name="x" size={11} />
                      </button>
                    ) : null}
                  </div>
                ))
              )}
            </div>
            <div className="row" style={{ padding: 8, gap: 6, borderBottom: "1px solid var(--border)" }}>
              <input
                className="input mono grow"
                value={urlInput}
                onChange={(event) => setUrlInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") void navigate();
                }}
                placeholder="https://app.example.com"
                aria-label="Address bar"
                disabled={!isOpen}
              />
              <button className="btn primary" onClick={() => void navigate()} disabled={!isOpen || busy}>
                Go
              </button>
              <button
                className="btn"
                onClick={() => setReloadKey((key) => key + 1)}
                disabled={!isOpen || frameUrl === "about:blank"}
                title="Reload page"
              >
                <Icon name="refresh" size={13} />
              </button>
              <button
                className="btn"
                onClick={() => void openExternal(frameUrl)}
                disabled={frameUrl === "about:blank"}
                title="Open in the system browser"
              >
                <Icon name="external" size={13} /> Open externally
              </button>
            </div>
            {activeSession && activeSession.status === "closed" ? (
              <div className="banner" style={{ margin: 8 }}>This browser tab is closed. Open a new tab to continue browsing.</div>
            ) : null}
            <div style={{ flex: "1 1 auto", minHeight: 420, background: "#0b0f13" }}>
              {activeSession ? (
                <BrowserView url={frameUrl} title={activeSession.title} reloadKey={reloadKey} />
              ) : (
                <EmptyState
                  title="No browser tab"
                  action={
                    currentProject ? (
                      <button className="btn primary sm" onClick={() => void createSession()}>
                        Open a browser tab
                      </button>
                    ) : undefined
                  }
                >
                  Open a tab for this project. Visits are recorded in the project history.
                </EmptyState>
              )}
            </div>
            {frameUrl !== "about:blank" ? (
              <div className="small muted" style={{ padding: "6px 10px", borderTop: "1px solid var(--border)" }}>
                If the page stays blank, the site may block embedding (X-Frame-Options or CSP). Use Open externally and save an
                observation with the URL.
              </div>
            ) : null}
          </div>

          <div className="stack">
            <div className="panel">
              <div className="panel-header">
                <span>History</span>
                <div className="right faint small">{history.length}</div>
              </div>
              <div className="panel-body stack" style={{ gap: 6 }}>
                {history.length === 0 ? (
                  <div className="muted small">Visited pages for this tab appear here.</div>
                ) : (
                  history.map((item) => (
                    <button
                      key={item.id}
                      className="btn ghost sm"
                      style={{ display: "block", textAlign: "left", height: "auto", whiteSpace: "normal", padding: "5px 6px" }}
                      onClick={() => {
                        if (isOpen) void navigate(item.url);
                      }}
                      disabled={!isOpen}
                    >
                      <div className="mono small truncate">{item.url}</div>
                      <div className="faint small">{formatTime(item.visited_at)}</div>
                    </button>
                  ))
                )}
              </div>
            </div>
            <div className="panel">
              <div className="panel-header">Active tab</div>
              <div className="panel-body">
                {activeSession ? (
                  <dl className="kv">
                    <dt>Status</dt>
                    <dd>
                      <span className={`badge ${activeSession.status === "open" ? "ok" : ""}`}>{activeSession.status}</span>
                    </dd>
                    <dt>Current URL</dt>
                    <dd className="mono small truncate" title={activeSession.url}>{activeSession.url}</dd>
                    <dt>Title</dt>
                    <dd className="small">{activeSession.title || "-"}</dd>
                    <dt>Opened</dt>
                    <dd className="small">{formatTime(activeSession.created_at)}</dd>
                  </dl>
                ) : (
                  <div className="muted small">No active tab.</div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {showSave && activeSession ? (
        <Modal
          title="Save page as observation"
          onClose={() => setShowSave(false)}
          footer={
            <>
              <button className="btn ghost" onClick={() => setShowSave(false)} disabled={savingObs}>
                Cancel
              </button>
              <button className="btn primary" onClick={() => void saveObservation()} disabled={savingObs}>
                {savingObs ? "Saving..." : "Save observation"}
              </button>
            </>
          }
        >
          <div className="field">
            <label htmlFor="b-title">Title (optional)</label>
            <input
              id="b-title"
              className="input"
              value={obsForm.title}
              onChange={(event) => setObsForm({ ...obsForm, title: event.target.value })}
              placeholder={activeSession.title || activeSession.url}
            />
          </div>
          <div className="field">
            <label htmlFor="b-summary">Summary</label>
            <textarea
              id="b-summary"
              className="textarea"
              rows={4}
              value={obsForm.summary}
              onChange={(event) => setObsForm({ ...obsForm, summary: event.target.value })}
              placeholder="What did you observe on this page?"
            />
          </div>
          <div className="small muted">
            URL <span className="mono">{activeSession.url}</span> is stored with the observation and labelled against the
            confirmed scope.
          </div>
        </Modal>
      ) : null}
    </div>
  );
}
