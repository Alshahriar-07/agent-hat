"""Tool catalogue, health, and per-project tool enablement routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..errors import not_found
from ..schemas import ProjectToolsUpdate
from ..security.auth import require_api_token
from ..services.broker import enabled_tools_for_project, set_enabled_tools
from ..tools.detection import detect_tool
from ..tools.registry import BUILTIN_TOOLS, EXTERNAL_TOOLS

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


def _tools_payload() -> dict:
    builtin = [
        {
            "name": spec.name,
            "description": spec.description,
            "risk_class": spec.risk_class,
            "capabilities": list(spec.capabilities),
            "is_builtin": True,
            "requires_approval": spec.approval_required,
            "requires_target": spec.requires_target,
            "installed": True,
            "path": None,
            "version": None,
        }
        for spec in BUILTIN_TOOLS.values()
    ]
    external = []
    for name, meta in EXTERNAL_TOOLS.items():
        detected = detect_tool(meta["binary"])
        external.append(
            {
                "name": name,
                "description": meta["description"],
                "risk_class": meta["risk_class"],
                "capabilities": list(meta["capabilities"]),
                "is_builtin": False,
                "requires_approval": True,
                "requires_target": True,
                "installed": detected["installed"],
                "path": detected["path"],
                "version": detected["version"],
            }
        )
    return {"tools": builtin, "external": external}


@router.get("/tools")
async def list_tools() -> dict:
    return _tools_payload()


@router.get("/tools/{name}/health")
async def tool_health(name: str) -> dict:
    if name in BUILTIN_TOOLS:
        return {"name": name, "ok": True, "installed": True, "detail": "Built-in tool is available."}
    meta = EXTERNAL_TOOLS.get(name)
    if meta is None:
        raise not_found("Tool", name)
    detected = detect_tool(meta["binary"])
    return {
        "name": name,
        "ok": detected["installed"],
        "installed": detected["installed"],
        "path": detected["path"],
        "version": detected["version"],
        "detail": "Installed." if detected["installed"] else f"'{meta['binary']}' was not found on PATH.",
    }


@router.get("/projects/{project_id}/tools")
async def project_tools(request: Request, project_id: str) -> dict:
    with db_session(request) as conn:
        from ..services.projects import get_project

        get_project(conn, project_id)
        enabled = sorted(enabled_tools_for_project(conn, project_id))
        return {
            "enabled": enabled,
            "available": sorted(list(BUILTIN_TOOLS.keys()) + list(EXTERNAL_TOOLS.keys())),
        }


@router.put("/projects/{project_id}/tools")
async def update_project_tools(request: Request, project_id: str, body: ProjectToolsUpdate) -> dict:
    with db_session(request) as conn:
        enabled = set_enabled_tools(conn, project_id, body.enabled)
        return {"enabled": enabled}
