"""Audit events route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..security.auth import require_api_token
from ..services import audit

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/audit/events")
async def list_audit_events(
    request: Request,
    project_id: str | None = None,
    actor: str | None = None,
    decision: str | None = None,
    limit: int = 200,
) -> dict:
    with db_session(request) as conn:
        return {
            "events": audit.list_events(conn, project_id=project_id, limit=limit, actor=actor, decision=decision)
        }
