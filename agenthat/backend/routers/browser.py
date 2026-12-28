"""Browser session, history, and observation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..schemas import (
    BrowserHistoryCreate,
    BrowserObservationCreate,
    BrowserSessionCreate,
    BrowserSessionUpdate,
)
from ..security.auth import require_api_token
from ..services import browser as svc

router = APIRouter(prefix="/api/browser", dependencies=[Depends(require_api_token)])


def _execution(request: Request):
    return request.app.state.services.execution


@router.get("/sessions")
async def list_sessions(request: Request, project_id: str | None = None) -> dict:
    with db_session(request) as conn:
        return {"sessions": svc.list_sessions(conn, project_id=project_id)}


@router.post("/sessions", status_code=201)
async def create_session(request: Request, body: BrowserSessionCreate) -> dict:
    with db_session(request) as conn:
        return svc.create_session(conn, body.project_id, execution=_execution(request))


@router.patch("/sessions/{session_id}")
async def update_session(request: Request, session_id: str, body: BrowserSessionUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_session(conn, session_id, body.model_dump(exclude_unset=True))


@router.post("/sessions/{session_id}/history", status_code=201)
async def add_history(request: Request, session_id: str, body: BrowserHistoryCreate) -> dict:
    with db_session(request) as conn:
        return svc.add_history(conn, session_id, body.url, body.title, execution=_execution(request))


@router.get("/sessions/{session_id}/history")
async def get_history(request: Request, session_id: str, limit: int = 100) -> dict:
    with db_session(request) as conn:
        return {"history": svc.history(conn, session_id, limit)}


@router.post("/sessions/{session_id}/save-observation", status_code=201)
async def save_observation(request: Request, session_id: str, body: BrowserObservationCreate) -> dict:
    with db_session(request) as conn:
        return svc.save_observation(
            conn,
            session_id,
            title=body.title,
            summary=body.summary,
            target=body.target,
            data=body.data,
            execution=_execution(request),
        )


@router.post("/sessions/{session_id}/close")
async def close_session(request: Request, session_id: str) -> dict:
    with db_session(request) as conn:
        return svc.close_session(conn, session_id, execution=_execution(request))
