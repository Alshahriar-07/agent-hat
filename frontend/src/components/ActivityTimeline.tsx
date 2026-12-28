import type { ActivityEvent } from "../lib/types";
import { formatTime } from "./states";

interface Description {
  label: string;
  detail?: string;
  tone: "ok" | "amber" | "red" | "accent" | "";
}

export function describeEvent(event: ActivityEvent): Description {
  const p = (event.payload ?? {}) as Record<string, any>;
  switch (event.event_type) {
    case "task.started":
      return { label: "Task started", tone: "accent" };
    case "task.plan_ready":
      return {
        label: "Plan ready",
        detail: Array.isArray(p.steps)
          ? p.steps.map((step: any, index: number) => `${index + 1}. ${step.label}`).join("\n")
          : undefined,
        tone: "accent",
      };
    case "step.started":
      return {
        label: `${p.tool_name ?? "Tool"} requested`,
        detail: p.args ? JSON.stringify(p.args) : undefined,
        tone: "",
      };
    case "tool.completed": {
      let detail = p.error || "";
      if (!detail && p.output) {
        const output = p.output as Record<string, any>;
        if (typeof output.status === "number") {
          detail = `HTTP ${output.status} · ${String(output.body_preview ?? "").slice(0, 400)}`;
        } else if (Array.isArray(output.addresses)) {
          detail = output.addresses.join(", ");
        } else if (output.observation_id) {
          detail = `Observation saved (${output.scope_status ?? ""})`;
        } else if (output.finding_id) {
          detail = `Finding draft saved (${output.status ?? "draft"})`;
        } else if (typeof output.stdout === "string") {
          detail = `exit ${output.exit_code}${output.timed_out ? " (timed out)" : ""}\n${output.stdout.slice(0, 600)}`;
        } else {
          detail = JSON.stringify(output).slice(0, 400);
        }
      }
      return { label: `${p.tool_name ?? "Tool"} ${p.ok === false ? "failed" : "completed"}`, detail, tone: p.ok === false ? "red" : "ok" };
    }
    case "step.completed":
      return { label: `Step ${p.ok === false ? "failed" : "completed"}`, tone: p.ok === false ? "red" : "ok" };
    case "tool.denied":
      return { label: `Denied by policy: ${p.code ?? "denied"}`, detail: p.reason, tone: "red" };
    case "task.waiting_approval":
      return {
        label: `Approval needed for ${p.tool_name ?? "tool"}`,
        detail: `${JSON.stringify(p.args ?? {})}\n${p.reason ?? ""}`,
        tone: "amber",
      };
    case "tool.approved":
      return { label: `Approved: ${p.tool_name ?? "tool"}`, tone: "ok" };
    case "tool.rejected":
      return { label: `Rejected: ${p.tool_name ?? "tool"}`, tone: "red" };
    case "task.paused":
      return { label: "Task paused", tone: "amber" };
    case "task.resumed":
      return { label: "Task resumed", tone: "accent" };
    case "task.completed":
      return { label: "Task completed", detail: p.summary, tone: "ok" };
    case "task.failed":
      return { label: "Task failed", detail: p.message, tone: "red" };
    case "task.cancelled":
      return { label: "Task cancelled", detail: p.message, tone: "red" };
    default:
      return { label: event.event_type, tone: "" };
  }
}

export function ActivityTimeline({ events }: { events: ActivityEvent[] }) {
  if (events.length === 0) {
    return <div className="muted small">Events appear here as the agent works.</div>;
  }
  const ordered = [...events].reverse();
  return (
    <div className="stack" style={{ gap: 0 }}>
      {ordered.map((event) => {
        const info = describeEvent(event);
        return (
          <div
            key={event.id}
            style={{
              display: "flex",
              gap: 10,
              padding: "8px 0",
              borderBottom: "1px solid rgba(31,40,49,0.65)",
            }}
          >
            <span className="dot" style={{ marginTop: 6 }} data-tone={info.tone} />
            <div className="grow">
              <div className="row between" style={{ gap: 8 }}>
                <span className={`small strong`} style={{ color: info.tone === "red" ? "#ff9a9d" : info.tone === "amber" ? "var(--amber)" : info.tone === "ok" ? "var(--green)" : undefined }}>
                  {info.label}
                </span>
                <span className="faint small" style={{ flex: "0 0 auto" }}>
                  {formatTime(event.created_at)}
                </span>
              </div>
              {info.detail ? (
                <div className="small muted mono" style={{ whiteSpace: "pre-wrap", marginTop: 3, maxHeight: 200, overflow: "auto", wordBreak: "break-word" }}>
                  {info.detail}
                </div>
              ) : null}
            </div>
          </div>
        );
      })}
    </div>
  );
}
