"""Deterministic, fail-closed authorization scope evaluation."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

LabelRe = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
MAX_TARGET_LENGTH = 2048


@dataclass(frozen=True)
class NormalizedTarget:
    kind: Literal["host", "wildcard", "ip", "cidr", "url"]
    host: str = ""
    port: int | None = None
    network: ipaddress.IPv4Network | ipaddress.IPv6Network | None = None

    def display(self) -> str:
        if self.kind == "cidr" and self.network is not None:
            return str(self.network)
        if self.kind == "wildcard":
            return f"*.{self.host}"
        if self.kind == "url":
            suffix = f":{self.port}" if self.port else ""
            return f"{self.host}{suffix}"
        return self.host


@dataclass(frozen=True)
class ScopeRules:
    allow: tuple[str, ...] = ()
    deny: tuple[str, ...] = ()
    constraints: dict[str, Any] = field(default_factory=dict)
    confirmed: bool = False
    version: int | None = None
    scope_version_id: str | None = None

    @classmethod
    def from_version(cls, row: Any) -> "ScopeRules":
        from ..utils import loads

        return cls(
            allow=tuple(loads(row["allow_rules"], []) or []),
            deny=tuple(loads(row["deny_rules"], []) or []),
            constraints=loads(row["constraints"], {}) or {},
            confirmed=bool(row["confirmed_at"]),
            version=row["version"],
            scope_version_id=row["id"],
        )


@dataclass(frozen=True)
class ScopeDecision:
    decision: Literal["allow", "deny", "needs_review"]
    code: str
    reason: str

    @property
    def allowed(self) -> bool:
        return self.decision == "allow"


def _normalize_hostname(value: str) -> str | None:
    host = value.strip().strip("[]").rstrip(".")
    if not host or len(host) > 253:
        return None
    try:
        host = host.encode("idna").decode("ascii").lower()
    except (UnicodeError, ValueError):
        return None
    labels = host.split(".")
    if any(not LabelRe.match(label) for label in labels):
        return None
    return host


def _parse_port(value: str | None) -> int | None | bool:
    """Return int port, None when absent, or False when invalid."""
    if value is None or value == "":
        return None
    try:
        port = int(value)
    except (TypeError, ValueError):
        return False
    if 1 <= port <= 65535:
        return port
    return False


def normalize_target(raw: str) -> NormalizedTarget | None:
    """Normalize a user or tool supplied target. Return None when malformed."""
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    if not value or len(value) > MAX_TARGET_LENGTH:
        return None
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return None

    if value.startswith("*."):
        host = _normalize_hostname(value[2:])
        if host is None:
            return None
        return NormalizedTarget(kind="wildcard", host=host)

    if "*" in value or ("?" in value and "://" not in value):
        return None

    if "://" in value:
        try:
            parsed = urlsplit(value)
        except ValueError:
            return None
        if parsed.scheme.lower() not in {"http", "https"}:
            return None
        if parsed.username or parsed.password:
            return None
        host_part = parsed.hostname
        if not host_part:
            return None
        try:
            ip = ipaddress.ip_address(host_part)
        except ValueError:
            host = _normalize_hostname(host_part)
            if host is None:
                return None
            port = _parse_port(parsed.port if parsed.port is not None else None)
            if port is False:
                return None
            return NormalizedTarget(kind="url", host=host, port=port)
        port = _parse_port(parsed.port if parsed.port is not None else None)
        if port is False:
            return None
        return NormalizedTarget(kind="url", host=str(ip), port=port)

    if "/" in value:
        try:
            network = ipaddress.ip_network(value, strict=False)
        except ValueError:
            return None
        return NormalizedTarget(kind="cidr", network=network)

    try:
        ip = ipaddress.ip_address(value)
        return NormalizedTarget(kind="ip", host=str(ip))
    except ValueError:
        pass

    # host[:port]
    host_value = value
    port_value: str | None = None
    if value.count(":") == 1:
        host_value, port_value = value.split(":", 1)
        if not port_value.isdigit():
            return None
        port = _parse_port(port_value)
        if port is False:
            return None
    elif ":" in value:
        return None
    else:
        port = None
    host = _normalize_hostname(host_value)
    if host is None:
        return None
    return NormalizedTarget(kind="host", host=host, port=port)


def _port_matches(rule: NormalizedTarget, target: NormalizedTarget) -> bool:
    if rule.port is None:
        return True
    return target.port == rule.port


def _ip_of(target: NormalizedTarget) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if target.kind == "ip":
        try:
            return ipaddress.ip_address(target.host)
        except ValueError:
            return None
    return None


def _rule_matches(rule: NormalizedTarget, target: NormalizedTarget) -> bool:
    if not _port_matches(rule, target):
        return False
    if rule.kind == "cidr" and rule.network is not None:
        if target.kind == "cidr" and target.network is not None:
            return target.network.version == rule.network.version and target.network.subnet_of(rule.network)
        ip = _ip_of(target)
        return bool(ip and ip.version == rule.network.version and ip in rule.network)
    if rule.kind == "wildcard":
        if not target.host:
            return False
        if target.kind == "wildcard":
            return target.host == rule.host or target.host.endswith("." + rule.host)
        return target.host.endswith("." + rule.host) and target.host != rule.host
    if rule.kind == "ip":
        return target.host == rule.host or (target.kind == "cidr" and target.network is not None and str(target.network.network_address) == rule.host and target.network.num_addresses == 1)
    # host or url rule matches by host
    return bool(target.host) and target.host == rule.host


def _parse_rules(values: tuple[str, ...]) -> tuple[list[NormalizedTarget], list[str]]:
    parsed: list[NormalizedTarget] = []
    invalid: list[str] = []
    for raw in values:
        target = normalize_target(raw)
        if target is None:
            invalid.append(raw)
        else:
            parsed.append(target)
    return parsed, invalid


def evaluate(rules: ScopeRules, target: str | NormalizedTarget) -> ScopeDecision:
    """Evaluate a target against confirmed scope. Anything uncertain is denied."""
    normalized = target if isinstance(target, NormalizedTarget) else normalize_target(target)
    if normalized is None:
        return ScopeDecision("deny", "malformed_target", "Target could not be parsed.")
    if not rules.confirmed:
        return ScopeDecision("deny", "scope_unconfirmed", "Project scope is not confirmed.")

    deny_targets, _ = _parse_rules(rules.deny)
    for rule in deny_targets:
        if _rule_matches(rule, normalized):
            return ScopeDecision("deny", "excluded", f"Target {normalized.display()} matches an exclusion rule.")

    allow_targets, invalid_allow = _parse_rules(rules.allow)
    if not allow_targets:
        return ScopeDecision("deny", "no_scope", "No valid allow rules are defined.")

    for rule in allow_targets:
        if _rule_matches(rule, normalized):
            return ScopeDecision("allow", "in_scope", f"Target {normalized.display()} is inside the allowed scope.")

    # A wildcard allow rule does not cover its apex; ask the user to decide.
    if normalized.host and normalized.kind in {"host", "url"}:
        for rule in allow_targets:
            if rule.kind == "wildcard" and normalized.host == rule.host:
                return ScopeDecision(
                    "needs_review",
                    "wildcard_apex",
                    f"Target {normalized.display()} is the apex of wildcard rule *.{rule.host}; confirm explicitly.",
                )

    return ScopeDecision("deny", "out_of_scope", f"Target {normalized.display()} is not in the allowed scope.")


def validate_rules(allow: list[str], deny: list[str]) -> list[str]:
    """Return human-readable problems for scope rule lists (empty when valid)."""
    problems: list[str] = []
    for label, values in (("allow", allow), ("deny", deny)):
        if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
            problems.append(f"{label} rules must be a list of strings.")
            continue
        for raw in values:
            if normalize_target(raw) is None:
                problems.append(f"Invalid {label} rule: {raw!r}")
    return problems
