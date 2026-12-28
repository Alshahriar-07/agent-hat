"""Observation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..schemas import ObservationCreate, ObservationImport, ObservationUpdate
from ..security.auth import require_api_token
from ..services import observations as svc

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/observations")
async def list_observations(
    request: Request,
    project_id: str | None = None,
    source: str | None = None,
    scope_status: str | None = None,
    limit: int = 300,
) -> dict:
    with db_session(request) as conn:
        return {
            "observations": svc.list_observations(
                conn, project_id=project_id, source=source, scope_status=scope_status, limit=limit
            )
        }


@router.post("/observations", status_code=201)
async def create_observation(request: Request, body: ObservationCreate) -> dict:
    with db_session(request) as conn:
        return svc.create_observation(
            conn,
            body.project_id,
            title=body.title,
            summary=body.summary,
            target=body.target,
            data=body.data,
            source=body.source,
            actor="user",
            execution=request.app.state.services.execution,
        )


@router.post("/observations/import", status_code=201)
async def import_observations(request: Request, body: ObservationImport) -> dict:
    with db_session(request) as conn:
        created = svc.import_observations(
            conn,
            body.project_id,
            [item.model_dump() for item in body.observations],
            execution=request.app.state.services.execution,
        )
        return {"observations": created}


@router.get("/observations/{obs_id}")
async def get_observation(request: Request, obs_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_observation(conn, obs_id)


@router.patch("/observations/{obs_id}")
async def update_observation(request: Request, obs_id: str, body: ObservationUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_observation(conn, obs_id, body.model_dump(exclude_unset=True))


@router.delete("/observations/{obs_id}")
async def delete_observation(request: Request, obs_id: str) -> dict:
    with db_session(request) as conn:
        svc.delete_observation(conn, obs_id)
    return {"ok": True}
