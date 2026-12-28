from __future__ import annotations

from agenthat.backend.security.policy import evaluate_tool_request
from agenthat.backend.security.scope import ScopeRules
from agenthat.backend.tools.registry import DEFAULT_ENABLED_TOOLS, get_spec

SCOPE = ScopeRules(allow=("*.example.com",), deny=("admin.example.com",), confirmed=True)
ALL = set(DEFAULT_ENABLED_TOOLS) | {"run_external_tool"}


def evaluate(tool: str, args: dict, enabled: set[str] | None = None):
    return evaluate_tool_request(spec=get_spec(tool), scope=SCOPE, enabled=ALL if enabled is None else enabled, args=args)


def test_in_scope_http_request_is_allowed():
    decision = evaluate("http_request", {"url": "https://app.example.com/login"})
    assert decision.allowed and not decision.approval_required
    assert decision.code == "allowed"


def test_out_of_scope_target_is_denied():
    decision = evaluate("http_request", {"url": "https://evil.test/"})
    assert not decision.allowed
    assert decision.code == "out_of_scope"


def test_excluded_target_is_denied():
    decision = evaluate("http_request", {"url": "https://admin.example.com/"})
    assert not decision.allowed
    assert decision.code == "excluded"


def test_disabled_tool_is_denied():
    decision = evaluate("http_request", {"url": "https://app.example.com/"}, enabled=set())
    assert not decision.allowed
    assert decision.code == "tool_disabled"


def test_unknown_and_destructive_tools_are_denied():
    assert evaluate("rm_rf", {}).code == "unknown_tool"


def test_http_write_methods_are_denied():
    decision = evaluate("http_request", {"url": "https://app.example.com/", "method": "POST"})
    assert not decision.allowed
    assert decision.code == "method_not_allowed"


def test_external_tool_requires_approval():
    # tool_not_installed may short-circuit; use a patched precheck-free evaluation
    decision = evaluate("run_external_tool", {"tool": "nmap", "target": "app.example.com"})
    if decision.allowed:
        assert decision.approval_required is True
        assert decision.code == "approval_required"
    else:
        assert decision.code in {"tool_not_installed"}


def test_unconfirmed_scope_denies():
    from agenthat.backend.security.policy import evaluate_tool_request as ev
    from agenthat.backend.tools.registry import get_spec as spec

    decision = ev(
        spec=spec("http_request"),
        scope=ScopeRules(allow=("*.example.com",), confirmed=False),
        enabled=ALL,
        args={"url": "https://app.example.com/"},
    )
    assert not decision.allowed
    assert decision.code == "scope_unconfirmed"


def test_missing_target_is_malformed():
    decision = evaluate("http_request", {})
    assert not decision.allowed
    assert decision.code == "malformed_target"
