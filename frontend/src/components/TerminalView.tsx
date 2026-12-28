import { useEffect, useRef } from "react";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { api, openEventStream } from "../lib/api";

export function TerminalView({ sessionId, onExit }: { sessionId: string; onExit?: () => void }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const onExitRef = useRef(onExit);
  onExitRef.current = onExit;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const term = new Terminal({
      fontFamily: '"Cascadia Mono", "Cascadia Code", Consolas, monospace',
      fontSize: 13,
      theme: {
        background: "#07090b",
        foreground: "#d7dee5",
        cursor: "#35d0e0",
        selectionBackground: "rgba(53,208,224,0.3)",
      },
      cursorBlink: true,
      scrollback: 5000,
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    term.open(container);
    try {
      fit.fit();
    } catch {
      // ignore fit errors before layout settles
    }
    const controller = new AbortController();
    let disposed = false;

    const sendResize = () => {
      if (term.cols > 0 && term.rows > 0) {
        void api
          .post(`/api/terminal/sessions/${sessionId}/resize`, { cols: term.cols, rows: term.rows })
          .catch(() => undefined);
      }
    };

    const inputDisposable = term.onData((data) => {
      void api.post(`/api/terminal/sessions/${sessionId}/input`, { data }).catch(() => undefined);
    });

    const fitAndResize = () => {
      try {
        fit.fit();
      } catch {
        return;
      }
      sendResize();
    };
    sendResize();

    const observer = new ResizeObserver(() => fitAndResize());
    observer.observe(container);

    void openEventStream(
      `/api/terminal/sessions/${sessionId}/stream`,
      (event) => {
        if (event.event === "output") {
          const encoded = typeof event.data === "string" ? event.data : "";
          if (!encoded) return;
          try {
            const bytes = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
            term.write(bytes);
          } catch {
            // ignore malformed chunk
          }
        } else if (event.event === "exit") {
          term.writeln("\r\n\x1b[33m[session ended]\x1b[0m");
          onExitRef.current?.();
        }
      },
      controller.signal,
    ).catch(() => {
      if (!disposed) term.writeln("\r\n\x1b[31m[stream disconnected]\x1b[0m");
    });

    term.focus();
    return () => {
      disposed = true;
      controller.abort();
      observer.disconnect();
      inputDisposable.dispose();
      term.dispose();
    };
  }, [sessionId]);

  return <div ref={containerRef} style={{ width: "100%", height: "100%", padding: 6 }} />;
}
