import type { ReactNode } from "react";

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <div className="title">{title}</div>
      {children ? <div>{children}</div> : null}
      {action ? <div style={{ marginTop: 6 }}>{action}</div> : null}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error-state" role="alert">
      <div className="title">Request failed</div>
      <div>{message}</div>
      {onRetry ? (
        <button className="btn sm" onClick={onRetry} style={{ marginTop: 6 }}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function LoadingBlock({ lines = 4 }: { lines?: number }) {
  return (
    <div className="stack" aria-label="Loading" style={{ padding: 12 }}>
      {Array.from({ length: lines }).map((_, index) => (
        <div key={index} className="skeleton" style={{ width: `${70 + ((index * 13) % 25)}%` }} />
      ))}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = (status || "").toLowerCase();
  const tone =
    normalized.includes("confirm") || normalized.includes("ready") || normalized.includes("complete") || normalized === "open"
      ? "ok"
      : normalized.includes("review") || normalized.includes("wait") || normalized.includes("paused") || normalized.includes("draft")
        ? "amber"
        : normalized.includes("fail") || normalized.includes("cancel") || normalized.includes("denied")
          ? "red"
          : normalized.includes("running") || normalized.includes("planning") || normalized.includes("active")
            ? "accent"
            : "";
  return <span className={`badge ${tone}`}>{status.replace(/_/g, " ")}</span>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const normalized = (severity || "info").toLowerCase();
  const tone =
    normalized === "critical" || normalized === "high" ? "red" : normalized === "medium" ? "amber" : normalized === "low" ? "green" : "";
  return <span className={`badge ${tone}`}>{severity}</span>;
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(2)} MB`;
}
