import { useLocation, useNavigate } from "react-router-dom";
import { useBackend } from "../state/BackendContext";
import { useProjects } from "../state/ProjectsContext";
import { titleForPath } from "./nav";

export function TopBar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { status } = useBackend();
  const { projects, currentProjectId, setCurrentProjectId } = useProjects();

  const statusClass = status === "ready" ? "ok" : status === "connecting" ? "amber" : "red";
  const statusLabel = status === "ready" ? "Backend ready" : status === "connecting" ? "Connecting" : "Backend offline";

  return (
    <header className="topbar">
      <span className="topbar-title">{titleForPath(location.pathname)}</span>
      <span className="topbar-sep">/</span>
      <div className="project-switcher">
        <span>Project</span>
        <select
          className="select"
          style={{ height: 26, width: 220, fontSize: 12 }}
          value={currentProjectId ?? ""}
          onChange={(event) => {
            const value = event.target.value || null;
            setCurrentProjectId(value);
            if (value) navigate("/overview");
          }}
          aria-label="Current project"
        >
          <option value="">No project selected</option>
          {projects.map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
              {project.status === "archived" ? " (archived)" : ""}
            </option>
          ))}
        </select>
      </div>
      <div className="topbar-spacer" />
      <div className="row" title={statusLabel} style={{ gap: 6, fontSize: 11.5 }}>
        <span className={`dot ${statusClass}`} />
        <span className="muted">{statusLabel}</span>
      </div>
      <button className="btn sm ghost" onClick={() => navigate("/settings")} title="Open settings">
        Settings
      </button>
    </header>
  );
}
