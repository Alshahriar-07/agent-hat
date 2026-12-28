from __future__ import annotations

from agenthat.backend.security.scope import ScopeRules, evaluate, normalize_target, validate_rules


def rules(allow=(), deny=(), confirmed=True) -> ScopeRules:
    return ScopeRules(allow=tuple(allow), deny=tuple(deny), confirmed=confirmed)


def test_allow_exact_host():
    decision = evaluate(rules(["api.example.com"]), "api.example.com")
    assert decision.allowed
    assert decision.code == "in_scope"


def test_deny_wins_over_allow():
    decision = evaluate(rules(["*.example.com", "admin.example.com"], ["admin.example.com"]), "admin.example.com")
    assert decision.decision == "deny"
    assert decision.code == "excluded"


def test_wildcard_matches_subdomain():
    decision = evaluate(rules(["*.example.com"]), "app.staging.example.com")
    assert decision.allowed


def test_wildcard_apex_needs_review():
    decision = evaluate(rules(["*.example.com"]), "example.com")
    assert decision.decision == "needs_review"
    assert decision.code == "wildcard_apex"


def test_ip_and_cidr():
    assert evaluate(rules(["10.0.0.0/24"]), "10.0.0.5").allowed
    assert evaluate(rules(["10.0.0.0/24"]), "10.0.1.5").decision == "deny"


def test_url_normalization_and_port_rule():
    target = normalize_target("HTTPS://API.Example.com:8443/path?x=1")
    assert target is not None
    assert target.kind == "url"
    assert target.host == "api.example.com"
    assert target.port == 8443
    assert evaluate(rules(["api.example.com"]), target).allowed
    assert evaluate(rules(["api.example.com:443"]), "https://api.example.com:8443/").decision == "deny"
    assert evaluate(rules(["api.example.com:8443"]), "https://api.example.com:8443/").allowed


def test_malformed_target_is_denied():
    for bad in ["", "not a host", "http://", "ftp://example.com", "*.", "a..b", "http://user:pass@example.com"]:
        decision = evaluate(rules(["*.example.com"]), bad)
        assert decision.decision == "deny", bad


def test_unconfirmed_scope_denies():
    decision = evaluate(rules(["api.example.com"], confirmed=False), "api.example.com")
    assert decision.decision == "deny"
    assert decision.code == "scope_unconfirmed"


def test_empty_scope_denies():
    decision = evaluate(rules([]), "api.example.com")
    assert decision.decision == "deny"
    assert decision.code == "no_scope"


def test_validate_rules_lists_problems():
    problems = validate_rules(["good.example.com", "not a host"], ["also bad"])
    assert len(problems) == 2
    assert validate_rules(["*.example.com"], ["admin.example.com"]) == []
