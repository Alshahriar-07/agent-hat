import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api";
import { useBackend } from "../state/BackendContext";
import { ErrorState, LoadingBlock } from "../components/states";
import { useToast } from "../components/Toast";

type SettingsMap = Record<string, unknown>;

export function SettingsPage() {
  const toast = useToast();
  const { status, info, error: backendError, refresh } = useBackend();
  const [settings, setSettings] = useState<SettingsMap>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ settings: SettingsMap }>("/api/settings");
      setSettings(data.settings);
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function update(key: string, value: unknown) {
    setSettings((prev) => ({ ...prev, [key]: value }));
  }

  async function save() {
    setSaving(true);
    try {
      const values = {
        "general.theme": settings["general.theme"],
        "general.density": settings["general.density"],
        "general.confirm_destructive": settings["general.confirm_destructive"],
        "workspace.default_shell": settings["workspace.default_shell"],
        "privacy.redact_logs": settings["privacy.redact_logs"],
      };
      const data = await api.put<{ settings: SettingsMap }>("/api/settings", { values });
      setSettings(data.settings);
      toast("Settings saved.", "success");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  if (loading && Object.keys(settings).length === 0 && !error) {
    return (
      <div className="panel">
        <LoadingBlock lines={5} />
      </div>
    );
  }

  return (
    <div className="stack" style={{ maxWidth: 820 }}>
      <div className="page-header">
        <div>
          <h1>Settings</h1>
          <div className="desc">
            Local application settings. Security policy settings are read-only here and cannot be weakened from the UI.
          </div>
        </div>
        <div className="actions">
          <button className="btn primary" onClick={() => void save()} disabled={saving}>
            {saving ? "Saving..." : "Save settings"}
          </button>
        </div>
      </div>

      {error ? (
        <div className="panel">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : (
        <>
          <div className="panel">
            <div className="panel-header">General</div>
            <div className="panel-body">
              <div className="row wrap" style={{ alignItems: "flex-start", gap: 14 }}>
                <div className="field grow" style={{ minWidth: 220 }}>
                  <label htmlFor="set-theme">Theme</label>
                  <select id="set-theme" className="select" value={String(settings["general.theme"] ?? "graphite")} onChange={(event) => update("general.theme", event.target.value)}>
                    <option value="graphite">Graphite (dark)</option>
                  </select>
                  <span className="hint">One calm dark theme for the MVP.</span>
                </div>
                <div className="field grow" style={{ minWidth: 220 }}>
                  <label htmlFor="set-density">Density</label>
                  <select id="set-density" className="select" value={String(settings["general.density"] ?? "compact")} onChange={(event) => update("general.density", event.target.value)}>
                    <option value="compact">Compact</option>
                    <option value="comfortable">Comfortable</option>
                  </select>
                </div>
              </div>
              <label className="row small" style={{ gap: 8, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={Boolean(settings["general.confirm_destructive"])}
                  onChange={(event) => update("general.confirm_destructive", event.target.checked)}
                />
                Ask for confirmation before destructive actions
              </label>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">Workspace</div>
            <div className="panel-body">
              <div className="field" style={{ maxWidth: 300 }}>
                <label htmlFor="set-shell">Default terminal shell</label>
                <select
                  id="set-shell"
                  className="select"
                  value={String(settings["workspace.default_shell"] ?? "powershell")}
                  onChange={(event) => update("workspace.default_shell", event.target.value)}
                >
                  <option value="powershell">PowerShell</option>
                  <option value="cmd">Command Prompt</option>
                  <option value="wsl">WSL</option>
                </select>
                <span className="hint">Suggested shell for new terminal sessions.</span>
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">Privacy</div>
            <div className="panel-body stack" style={{ gap: 8 }}>
              <label className="row small" style={{ gap: 8, cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={Boolean(settings["privacy.redact_logs"])}
                  onChange={(event) => update("privacy.redact_logs", event.target.checked)}
                />
                Redact known secret patterns from log output where possible
              </label>
              <div className="row small muted" style={{ gap: 8 }}>
                <span className="badge ok">off</span> Telemetry and cloud sync are not available. All data stays on this machine.
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span>Security policy</span>
              <div className="right">
                <span className="badge accent">read-only</span>
              </div>
            </div>
            <div className="panel-body">
              <dl className="kv">
                <dt>Approval mode</dt>
                <dd>
                  <span className="mono">{String(settings["security.approval_mode"] ?? "standard")}</span> · elevated tools always
                  stop for explicit user approval and it cannot be disabled.
                </dd>
                <dt>Scope enforcement</dt>
                <dd>
                  <span className="mono">{String(settings["security.scope_enforcement"] ?? "backend")}</span> · every tool target is
                  checked in the backend against the confirmed project scope.
                </dd>
                <dt>Confirmed findings</dt>
                <dd>Only the user can set a finding to "Confirmed by User", regardless of any setting.</dd>
                <dt>Credentials</dt>
                <dd>API keys are stored only in the Windows Credential Manager and are never shown in the UI after saving.</dd>
              </dl>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span>Diagnostics</span>
              <div className="right">
                <button className="btn sm" onClick={() => void refresh()}>
                  Refresh
                </button>
              </div>
            </div>
            <div className="panel-body">
              {backendError && status !== "ready" ? <div className="banner error" style={{ marginBottom: 10 }}>{backendError}</div> : null}
              <dl className="kv">
                <dt>Backend status</dt>
                <dd>
                  <span className={`badge ${status === "ready" ? "ok" : status === "connecting" ? "amber" : "red"}`}>{status}</span>
                </dd>
                <dt>Version</dt>
                <dd className="mono">{info?.version ?? "-"}</dd>
                <dt>Data folder</dt>
                <dd className="mono small">{info?.data_dir ?? "-"}</dd>
                <dt>Mode</dt>
                <dd>{info ? (info.dev_mode ? "Development (launcher-managed, no installer)" : "Standard") : "-"}</dd>
                <dt>API binding</dt>
                <dd className="mono small">127.0.0.1 only · bearer token required on every /api request</dd>
              </dl>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
