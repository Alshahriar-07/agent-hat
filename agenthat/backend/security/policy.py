"""Tool policy gate: scope, enablement, risk class, and approval requirements."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from ..tools.registry import ToolSpec
from .scope import ScopeRules, evaluate


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    approval_required: bool
    code: str
    reason: str


def evaluate_tool_request(
    *,
    spec: ToolSpec | None,
    scope: ScopeRules,
    enabled: set[str],
    args: dict[str, Any],
) -> PolicyDecision:
    if spec is None:
        return PolicyDecision(False, False, "unknown_tool", "The requested tool is not in the catalogue.")
    if spec.name not in enabled:
        return PolicyDecision(False, False, "tool_disabled", f"Tool '{spec.name}' is not enabled for this project.")
    if spec.risk_class == "destructive":
        return PolicyDecision(False, False, "destructive_denied", f"Tool '{spec.name}' is destructive and is denied.")

    if spec.requires_target:
        if spec.name == "run_external_tool":
            external = str(args.get("tool") or "")
            if external not in {"nmap", "subfinder", "httpx", "nuclei"}:
                return PolicyDecision(False, False, "unknown_tool", f"External tool '{external}' is not allowlisted.")
        raw_target = args.get(spec.target_arg or "target")
        if not isinstance(raw_target, str) or not raw_target.strip():
            return PolicyDecision(False, False, "malformed_target", "The tool request has no valid target.")
        if spec.name == "http_request":
            method = str(args.get("method") or "GET").upper()
            if method not in {"GET", "HEAD"}:
                return PolicyDecision(False, False, "method_not_allowed", "Only read-only GET and HEAD requests are permitted.")
        decision = evaluate(scope, raw_target)
        if not decision.allowed:
            return PolicyDecision(
                False,
                False,
                decision.code,
                f"Target denied by scope: {decision.reason}",
            )

    if spec.risk_class in {"elevated", "destructive"}:
        return PolicyDecision(True, True, "approval_required", f"Tool '{spec.name}' requires explicit user approval.")
    return PolicyDecision(True, False, "allowed", f"Tool '{spec.name}' is allowed under the current policy.")
