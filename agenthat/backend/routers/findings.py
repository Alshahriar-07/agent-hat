"""Finding routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..schemas import FindingCreate, FindingUpdate
from ..security.auth import require_api_token
from ..services import findings as svc

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/findings")
async def list_findings(
    request: Request,
    project_id: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    limit: int = 200,
) -> dict:
    with db_session(request) as conn:
        return {"findings": svc.list_findings(conn, project_id=project_id, severity=severity, status=status, limit=limit)}


@router.post("/findings", status_code=201)
async def create_finding(request: Request, body: FindingCreate) -> dict:
    with db_session(request) as conn:
        data = body.model_dump(exclude={"project_id"})
        return svc.create_finding(
            conn, body.project_id, data, actor="user", execution=request.app.state.services.execution
        )


@router.get("/findings/{finding_id}")
async def get_finding(request: Request, finding_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_finding(conn, finding_id)


@router.patch("/findings/{finding_id}")
async def update_finding(request: Request, finding_id: str, body: FindingUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_finding(
            conn,
            finding_id,
            body.model_dump(exclude_unset=True),
            actor="user",
            execution=request.app.state.services.execution,
        )


@router.delete("/findings/{finding_id}")
async def delete_finding(request: Request, finding_id: str) -> dict:
    with db_session(request) as conn:
        svc.delete_finding(conn, finding_id)
    return {"ok": True}
