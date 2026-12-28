import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { ToastProvider } from "./components/Toast";
import { BackendProvider } from "./state/BackendContext";
import { ProjectsProvider } from "./state/ProjectsContext";
import { OverviewPage } from "./pages/OverviewPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ProjectDetailPage } from "./pages/ProjectDetailPage";
import { AgentPage } from "./pages/AgentPage";
import { ReconPage } from "./pages/ReconPage";
import { BrowserPage } from "./pages/BrowserPage";
import { TerminalPage } from "./pages/TerminalPage";
import { ToolsPage } from "./pages/ToolsPage";
import { FindingsPage } from "./pages/FindingsPage";
import { EvidencePage } from "./pages/EvidencePage";
import { ReportsPage } from "./pages/ReportsPage";
import { ProvidersPage } from "./pages/ProvidersPage";
import { SettingsPage } from "./pages/SettingsPage";
import { NotFoundPage } from "./pages/NotFoundPage";

export function App() {
  return (
    <BackendProvider>
      <ProjectsProvider>
        <ToastProvider>
          <HashRouter>
            <Routes>
              <Route element={<AppShell />}>
                <Route path="/" element={<Navigate to="/overview" replace />} />
                <Route path="/overview" element={<OverviewPage />} />
                <Route path="/projects" element={<ProjectsPage />} />
                <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
                <Route path="/agent" element={<AgentPage />} />
                <Route path="/recon" element={<ReconPage />} />
                <Route path="/browser" element={<BrowserPage />} />
                <Route path="/terminal" element={<TerminalPage />} />
                <Route path="/tools" element={<ToolsPage />} />
                <Route path="/findings" element={<FindingsPage />} />
                <Route path="/evidence" element={<EvidencePage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/providers" element={<ProvidersPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Route>
            </Routes>
          </HashRouter>
        </ToastProvider>
      </ProjectsProvider>
    </BackendProvider>
  );
}
