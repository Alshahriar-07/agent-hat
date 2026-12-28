import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../lib/api";
import type { TerminalSessionInfo } from "../lib/types";
import { useProjects } from "../state/ProjectsContext";
import { TerminalView } from "../components/TerminalView";
import { EmptyState, ErrorState, LoadingBlock } from "../components/states";
import { useToast } from "../components/Toast";
import { Icon } from "../components/Icons";

const SHELLS = [
  { id: "powershell", label: "PowerShell" },
  { id: "cmd", label: "Command Prompt" },
  { id: "wsl", label: "WSL" },
];

export function TerminalPage() {
  const toast = useToast();
  const { currentProject, currentProjectId } = useProjects();
  const [sessions, setSessions] = useState<TerminalSessionInfo[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [shell, setShell] = useState("powershell");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!currentProjectId) {
      setSessions([]);
      setActiveId(null);
      return;
    }
    setLoading(true);
    try {
      const data = await api.get<{ sessions: TerminalSessionInfo[] }>(
        `/api/terminal/sessions?project_id=${currentProjectId}`,
      );
      setSessions(data.sessions);
      setActiveId((prev) => (prev && data.sessions.some((s) => s.id === prev) ? prev : data.sessions[0]?.id ?? null));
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

  const activeSession = useMemo(() => sessions.find((s) => s.id === activeId) ?? null, [sessions, activeId]);

  async function createSession() {
    if (!currentProject) {
      toast("Select a project first.", "error");
      return;
    }
    setBusy(true);
    try {
      const created = await api.post<TerminalSessionInfo>("/api/terminal/sessions", {
        project_id: currentProject.id,
        shell,
        cols: 100,
        rows: 30,
      });
      setSessions((prev) => [...prev, created]);
      setActiveId(created.id);
      toast(`${SHELLS.find((s) => s.id === shell)?.label ?? shell} started in the project workspace.`, "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  }

  async function closeSession(id: string) {
    try {
      await api.del(`/api/terminal/sessions/${id}`);
      setSessions((prev) => {
        const remaining = prev.filter((s) => s.id !== id);
        if (activeId === id) setActiveId(remaining[0]?.id ?? null);
        return remaining;
      });
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  }

  return (
    <div className="stack" style={{ height: "100%" }}>
      <div className="page-header">
        <div>
          <h1>Terminal</h1>
          <div className="desc">
            Interactive shells start inside the selected project's workspace folder. Sessions use ConPTY when available and
            close when the backend stops.
          </div>
        </div>
        <div className="actions">
          <select className="select" style={{ width: 160 }} value={shell} onChange={(event) => setShell(event.target.value)} aria-label="Shell">
            {SHELLS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
          <button className="btn primary" onClick={() => void createSession()} disabled={!currentProject || busy}>
            <Icon name="plus" size={14} /> New terminal
          </button>
        </div>
      </div>

      {!currentProject ? (
        <div className="banner">Select a project in the top bar to open a terminal in its workspace.</div>
      ) : null}

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : loading && sessions.length === 0 ? (
        <div className="panel">
          <LoadingBlock lines={4} />
        </div>
      ) : (
        <div className="panel" style={{ display: "flex", flexDirection: "column", flex: "1 1 auto", minHeight: 360 }}>
          <div className="row wrap" style={{ padding: "6px 8px", borderBottom: "1px solid var(--border)", gap: 6 }}>
            {sessions.length === 0 ? (
              <span className="muted small">No open terminals.</span>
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
                  }}
                >
                  <button
                    className="btn ghost sm"
                    style={{ padding: 0, height: "auto", border: "none" }}
                    onClick={() => setActiveId(session.id)}
                  >
                    {session.title}
                  </button>
                  <span className="badge" style={{ height: 17 }}>{session.mode}</span>
                  <button
                    className="btn ghost icon-btn"
                    style={{ width: 20, height: 20 }}
                    onClick={() => void closeSession(session.id)}
                    aria-label={`Close ${session.title}`}
                  >
                    <Icon name="x" size={11} />
                  </button>
                </div>
              ))
            )}
          </div>
          <div style={{ flex: "1 1 auto", minHeight: 320, background: "var(--bg)" }}>
            {activeSession ? (
              <TerminalView sessionId={activeSession.id} onExit={() => void load()} />
            ) : (
              <EmptyState
                title="No terminal open"
                action={
                  currentProject ? (
                    <button className="btn primary sm" onClick={() => void createSession()} disabled={busy}>
                      Open a {shell} terminal
                    </button>
                  ) : undefined
                }
              >
                Terminals start in the project workspace folder. Shell output is streamed to this window only.
              </EmptyState>
            )}
          </div>
          {activeSession ? (
            <div className="row between small faint" style={{ padding: "5px 10px", borderTop: "1px solid var(--border)" }}>
              <span className="mono truncate">{activeSession.cwd}</span>
              <span>{activeSession.shell} · {activeSession.mode}</span>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
