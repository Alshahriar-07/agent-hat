import type { TaskStep } from "../lib/types";
import { StatusBadge } from "./states";

export function TaskPlan({ steps }: { steps: TaskStep[] }) {
  if (steps.length === 0) {
    return <div className="muted small">No plan steps yet. The agent creates a plan before the first tool call.</div>;
  }
  return (
    <div className="stack" style={{ gap: 6 }}>
      {steps.map((step) => (
        <div
          key={step.id}
          className="panel"
          style={{ background: "var(--bg-elevated)", borderColor: step.state === "waiting_approval" ? "rgba(224,163,58,0.45)" : "var(--border)" }}
        >
          <div className="panel-body" style={{ padding: "8px 10px" }}>
            <div className="row" style={{ alignItems: "flex-start" }}>
              <span className="mono faint" style={{ width: 18, flex: "0 0 auto" }}>
                {step.sequence}
              </span>
              <div className="grow">
                <div className="row wrap" style={{ gap: 6 }}>
                  <span className="strong">{step.label}</span>
                  <StatusBadge status={step.state} />
                </div>
                {step.tool_name ? (
                  <div className="mono small muted" style={{ marginTop: 3 }}>
                    {step.tool_name}
                    {step.tool_args && Object.keys(step.tool_args).length > 0
                      ? `  ${JSON.stringify(step.tool_args).slice(0, 180)}`
                      : ""}
                  </div>
                ) : null}
                {step.result ? (
                  <details style={{ marginTop: 4 }}>
                    <summary className="small muted" style={{ cursor: "pointer" }}>
                      Result
                    </summary>
                    <pre className="mono" style={{ margin: "4px 0 0", whiteSpace: "pre-wrap", maxHeight: 220, overflow: "auto", fontSize: 11.5 }}>
                      {JSON.stringify(step.result, null, 2)}
                    </pre>
                  </details>
                ) : null}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
