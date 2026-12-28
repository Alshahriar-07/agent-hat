import type { IconName } from "./Icons";

export interface NavItem {
  to: string;
  label: string;
  icon: IconName;
  section: string;
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/overview", label: "Overview", icon: "overview", section: "Workspace" },
  { to: "/projects", label: "Projects", icon: "projects", section: "Workspace" },
  { to: "/agent", label: "Agent", icon: "agent", section: "Workspace" },
  { to: "/recon", label: "Recon", icon: "recon", section: "Research" },
  { to: "/browser", label: "Browser", icon: "browser", section: "Research" },
  { to: "/terminal", label: "Terminal", icon: "terminal", section: "Research" },
  { to: "/tools", label: "Tools", icon: "tools", section: "Research" },
  { to: "/findings", label: "Findings", icon: "findings", section: "Output" },
  { to: "/evidence", label: "Evidence", icon: "evidence", section: "Output" },
  { to: "/reports", label: "Reports", icon: "reports", section: "Output" },
  { to: "/providers", label: "Providers", icon: "providers", section: "System" },
  { to: "/settings", label: "Settings", icon: "settings", section: "System" },
];

export function titleForPath(pathname: string): string {
  if (pathname.startsWith("/projects/")) return "Project";
  const found = NAV_ITEMS.find((item) => pathname === item.to || pathname.startsWith(`${item.to}/`));
  return found?.label ?? "AgentHat";
}
