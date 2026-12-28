import { Icon } from "./Icons";

interface PendingApproval {
  step_id: string;
  tool_name: string;
  args: Record<string, unknown>;
  reason: string;
}

export function ApprovalCard({
  pending,
  busy,
  onApprove,
  onReject,
}: {
  pending: PendingApproval;
  busy: boolean;
  onApprove: () => void;
  onReject: () => void;
}) {
  return (
    <div
      className="panel"
      style={{ borderColor: "rgba(224, 163, 58, 0.5)", background: "rgba(224, 163, 58, 0.06)" }}
      role="alertdialog"
      aria-label="Tool approval required"
    >
      <div className="panel-header" style={{ color: "var(--amber)" }}>
        <Icon name="alert" size={13} /> Approval required
      </div>
      <div className="panel-body stack" style={{ gap: 10 }}>
        <div>
          <div className="small faint">Tool</div>
          <div className="strong mono">{pending.tool_name}</div>
        </div>
        <div>
          <div className="small faint">Arguments</div>
          <pre className="mono" style={{ margin: "4px 0 0", whiteSpace: "pre-wrap", background: "var(--bg-elevated)", padding: 8, borderRadius: 4 }}>
            {JSON.stringify(pending.args, null, 2)}
          </pre>
        </div>
        <div className="small muted">{pending.reason}</div>
        <div className="row">
          <button className="btn primary" onClick={onApprove} disabled={busy}>
            <Icon name="check" size={13} /> Approve once
          </button>
          <button className="btn danger" onClick={onReject} disabled={busy}>
            <Icon name="x" size={13} /> Reject
          </button>
          <span className="small faint">Approval is for this single action only.</span>
        </div>
      </div>
    </div>
  );
}
