import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api, errorMessage } from "../lib/api";

export type BackendStatus = "connecting" | "ready" | "offline";

export interface BackendInfo {
  name: string;
  version: string;
  data_dir: string;
  dev_mode: boolean;
}

interface BackendContextValue {
  status: BackendStatus;
  info: BackendInfo | null;
  error: string | null;
  refresh: () => Promise<void>;
}

const BackendContext = createContext<BackendContextValue>({
  status: "connecting",
  info: null,
  error: null,
  refresh: async () => {},
});

export function BackendProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<BackendStatus>("connecting");
  const [info, setInfo] = useState<BackendInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number | null>(null);
  const alive = useRef(true);

  const refresh = useCallback(async () => {
    try {
      const data = await api.get<BackendInfo>("/api/system/info");
      if (!alive.current) return;
      setInfo(data);
      setStatus("ready");
      setError(null);
    } catch (err) {
      if (!alive.current) return;
      if (status !== "ready") setStatus("offline");
      setError(errorMessage(err));
    }
  }, [status]);

  useEffect(() => {
    alive.current = true;
    void refresh();
    timer.current = window.setInterval(() => {
      void refresh();
    }, 4000);
    return () => {
      alive.current = false;
      if (timer.current !== null) window.clearInterval(timer.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const value = useMemo(() => ({ status, info, error, refresh }), [status, info, error, refresh]);
  return <BackendContext.Provider value={value}>{children}</BackendContext.Provider>;
}

export function useBackend(): BackendContextValue {
  return useContext(BackendContext);
}
