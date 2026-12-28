import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { api, errorMessage } from "../lib/api";
import type { Project } from "../lib/types";
import { useBackend } from "./BackendContext";

const STORAGE_KEY = "agenthat.currentProjectId";

interface ProjectsContextValue {
  projects: Project[];
  currentProjectId: string | null;
  currentProject: Project | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  setCurrentProjectId: (id: string | null) => void;
}

const ProjectsContext = createContext<ProjectsContextValue>({
  projects: [],
  currentProjectId: null,
  currentProject: null,
  loading: false,
  error: null,
  refresh: async () => {},
  setCurrentProjectId: () => {},
});

function readStoredId(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function ProjectsProvider({ children }: { children: ReactNode }) {
  const { status } = useBackend();
  const [projects, setProjects] = useState<Project[]>([]);
  const [currentProjectId, setCurrentProjectIdState] = useState<string | null>(readStoredId);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const setCurrentProjectId = useCallback((id: string | null) => {
    setCurrentProjectIdState(id);
    try {
      if (id) window.localStorage.setItem(STORAGE_KEY, id);
      else window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage failures
    }
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<{ projects: Project[] }>("/api/projects");
      setProjects(data.projects);
      setError(null);
      setCurrentProjectIdState((prev) => {
        if (prev && data.projects.some((p) => p.id === prev)) return prev;
        const fallback = data.projects.find((p) => p.status === "active") ?? data.projects[0] ?? null;
        try {
          if (fallback) window.localStorage.setItem(STORAGE_KEY, fallback.id);
          else window.localStorage.removeItem(STORAGE_KEY);
        } catch {
          // ignore
        }
        return fallback ? fallback.id : null;
      });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (status === "ready") void refresh();
  }, [status, refresh]);

  const currentProject = useMemo(
    () => projects.find((project) => project.id === currentProjectId) ?? null,
    [projects, currentProjectId],
  );

  const value = useMemo(
    () => ({ projects, currentProjectId, currentProject, loading, error, refresh, setCurrentProjectId }),
    [projects, currentProjectId, currentProject, loading, error, refresh, setCurrentProjectId],
  );

  return <ProjectsContext.Provider value={value}>{children}</ProjectsContext.Provider>;
}

export function useProjects(): ProjectsContextValue {
  return useContext(ProjectsContext);
}
