import { NavLink } from "react-router-dom";
import { NAV_ITEMS } from "./nav";
import { Icon } from "./Icons";
import { useProjects } from "../state/ProjectsContext";

const SECTION_ORDER = ["Workspace", "Research", "Output", "System"];

export function Sidebar() {
  const { projects } = useProjects();
  const activeCount = projects.filter((project) => project.status === "active").length;

  return (
    <aside className="sidebar">
      <div className="brand">
        <img src="/icon.png" alt="" />
        <div className="brand-text">
          <div className="brand-name">AGENTHAT</div>
        </div>
        <span className="brand-sub">v0.1</span>
      </div>
      <nav className="nav" aria-label="Main navigation">
        {SECTION_ORDER.map((section) => (
          <div key={section}>
            <div className="nav-section">{section}</div>
            {NAV_ITEMS.filter((item) => item.section === section).map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
                title={item.label}
              >
                <Icon name={item.icon} />
                <span className="label">{item.label}</span>
                {item.to === "/projects" && activeCount > 0 ? <span className="nav-badge">{activeCount}</span> : null}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span>LOCAL WORKSTATION</span>
        <span>authorized scope only</span>
      </div>
    </aside>
  );
}
