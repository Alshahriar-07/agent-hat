import { EmptyState } from "./states";

/**
 * Pluggable page renderer for the research browser.
 *
 * The current implementation embeds the page in a sandboxed iframe inside the
 * React app. Tauri 2 child webviews are not stable on all targets, so this is
 * the modular slot for a future native child-webview implementation: replace
 * the body of this component and keep the same props.
 */
export interface BrowserViewProps {
  url: string;
  title: string;
  reloadKey: number;
}

export function BrowserView({ url, title, reloadKey }: BrowserViewProps) {
  if (!url || url === "about:blank") {
    return (
      <EmptyState title="No page loaded">
        Enter an in-scope URL in the address bar and press Go. Some sites block embedding with X-Frame-Options; use Open
        externally for those.
      </EmptyState>
    );
  }
  return (
    <iframe
      key={`${reloadKey}-${url}`}
      src={url}
      title={title || url}
      sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"
      referrerPolicy="no-referrer"
      style={{ width: "100%", height: "100%", border: 0, background: "#ffffff" }}
    />
  );
}
