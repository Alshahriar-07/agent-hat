"""Built-in tool catalogue and external tool allowlist."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

RiskClass = Literal["routine", "elevated", "destructive"]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    risk_class: RiskClass
    capabilities: tuple[str, ...] = ()
    requires_target: bool = False
    target_arg: str | None = None
    params_schema: dict[str, Any] = field(default_factory=dict)

    @property
    def approval_required(self) -> bool:
        return self.risk_class != "routine"

    def model_schema(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "parameters": self.params_schema}


def _obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required or [], "additionalProperties": False}


BUILTIN_TOOLS: dict[str, ToolSpec] = {
    "http_request": ToolSpec(
        name="http_request",
        description="Send a read-only HTTP GET or HEAD request to an in-scope URL and return status, headers, and a body preview.",
        risk_class="routine",
        capabilities=("network.http", "read_only"),
        requires_target=True,
        target_arg="url",
        params_schema=_obj(
            {
                "url": {"type": "string", "description": "Absolute http(s) URL inside the confirmed scope."},
                "method": {"type": "string", "enum": ["GET", "HEAD"], "default": "GET"},
                "max_bytes": {"type": "integer", "minimum": 256, "maximum": 200000, "default": 65536},
            },
            ["url"],
        ),
    ),
    "dns_lookup": ToolSpec(
        name="dns_lookup",
        description="Resolve an in-scope hostname to IP addresses.",
        risk_class="routine",
        capabilities=("network.dns", "read_only"),
        requires_target=True,
        target_arg="host",
        params_schema=_obj({"host": {"type": "string", "description": "Hostname inside the confirmed scope."}}, ["host"]),
    ),
    "save_observation": ToolSpec(
        name="save_observation",
        description="Save a research observation to the current project for later triage and reporting.",
        risk_class="routine",
        capabilities=("project.write",),
        params_schema=_obj(
            {
                "title": {"type": "string"},
                "summary": {"type": "string"},
                "target": {"type": "string"},
                "data": {"type": "object"},
            },
            ["title"],
        ),
    ),
    "create_finding_draft": ToolSpec(
        name="create_finding_draft",
        description="Draft a security finding for user review. It is saved with status 'draft' and the user must confirm it.",
        risk_class="routine",
        capabilities=("project.write",),
        params_schema=_obj(
            {
                "title": {"type": "string"},
                "category": {"type": "string"},
                "severity": {"type": "string", "enum": ["info", "low", "medium", "high", "critical"]},
                "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                "asset": {"type": "string"},
                "description": {"type": "string"},
                "impact": {"type": "string"},
                "remediation": {"type": "string"},
            },
            ["title"],
        ),
    ),
    "update_note": ToolSpec(
        name="update_note",
        description="Create or update a project note by title with the given content.",
        risk_class="routine",
        capabilities=("project.write",),
        params_schema=_obj(
            {"title": {"type": "string"}, "content": {"type": "string"}},
            ["title"],
        ),
    ),
    "run_external_tool": ToolSpec(
        name="run_external_tool",
        description=(
            "Run an installed external security tool from a fixed allowlist against an in-scope target. "
            "Requires project enablement and explicit user approval for every run."
        ),
        risk_class="elevated",
        capabilities=("process.exec", "network.active"),
        requires_target=True,
        target_arg="target",
        params_schema=_obj(
            {
                "tool": {"type": "string", "enum": ["nmap", "subfinder", "httpx", "nuclei"]},
                "target": {"type": "string", "description": "In-scope host, URL, or IP."},
            },
            ["tool", "target"],
        ),
    ),
}

# Fixed command templates for external tools. No free-form arguments are accepted.
EXTERNAL_TOOLS: dict[str, dict[str, Any]] = {
    "nmap": {
        "binary": "nmap",
        "description": "Service and version discovery scan (top 100 TCP ports).",
        "capabilities": ["network.port_scan"],
        "risk_class": "elevated",
    },
    "subfinder": {
        "binary": "subfinder",
        "description": "Passive subdomain enumeration for a domain.",
        "capabilities": ["recon.subdomains"],
        "risk_class": "elevated",
    },
    "httpx": {
        "binary": "httpx",
        "description": "Probe an in-scope URL and report status, title, and technologies.",
        "capabilities": ["recon.probe"],
        "risk_class": "elevated",
    },
    "nuclei": {
        "binary": "nuclei",
        "description": "Template-based checks against an in-scope target.",
        "capabilities": ["vuln.scan"],
        "risk_class": "elevated",
    },
}

DEFAULT_ENABLED_TOOLS: list[str] = [
    "http_request",
    "dns_lookup",
    "save_observation",
    "create_finding_draft",
    "update_note",
]


def get_spec(name: str) -> ToolSpec | None:
    return BUILTIN_TOOLS.get(name)


def model_tool_schemas(enabled: set[str] | None = None) -> list[dict[str, Any]]:
    """JSON schemas for tools the model may request. Destructive tools are never exposed."""
    out: list[dict[str, Any]] = []
    for name, spec in BUILTIN_TOOLS.items():
        if spec.risk_class == "destructive":
            continue
        if enabled is not None and name not in enabled:
            continue
        out.append(spec.model_schema())
    return out


def external_command(tool: str, target: str) -> list[str]:
    """Build the fixed command for an allowlisted external tool."""
    meta = EXTERNAL_TOOLS.get(tool)
    if meta is None:
        raise ValueError(f"Unknown external tool: {tool}")
    binary = meta["binary"]
    if tool == "nmap":
        return [binary, "-sV", "-Pn", "-T3", "--top-ports", "100", target]
    if tool == "subfinder":
        return [binary, "-d", target, "-silent"]
    if tool == "httpx":
        return [binary, "-u", target, "-silent", "-json"]
    if tool == "nuclei":
        return [binary, "-u", target, "-silent", "-no-color"]
    raise ValueError(f"Unknown external tool: {tool}")
