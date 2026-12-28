"""Terminal session routes and output stream."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ..deps import db_session
from ..schemas import TerminalInput, TerminalResize, TerminalSessionCreate
from ..security.auth import require_api_token
from ..services import audit
from ..services.terminal import TerminalService

router = APIRouter(prefix="/api/terminal", dependencies=[Depends(require_api_token)])


def _svc(request: Request) -> TerminalService:
    return request.app.state.services.terminal


@router.get("/sessions")
async def list_sessions(request: Request, project_id: str | None = None) -> dict:
    return {"sessions": _svc(request).list(project_id)}


@router.post("/sessions", status_code=201)
async def create_session(request: Request, body: TerminalSessionCreate) -> dict:
    with db_session(request) as conn:
        return _svc(request).create(conn, body.project_id, body.shell, body.cols, body.rows)


@router.post("/sessions/{session_id}/input")
async def terminal_input(request: Request, session_id: str, body: TerminalInput) -> dict:
    _svc(request).write(session_id, body.data)
    return {"ok": True}


@router.post("/sessions/{session_id}/resize")
async def terminal_resize(request: Request, session_id: str, body: TerminalResize) -> dict:
    _svc(request).resize(session_id, body.cols, body.rows)
    return {"ok": True}


@router.get("/sessions/{session_id}/stream")
async def terminal_stream(request: Request, session_id: str):
    _svc(request).get(session_id)
    return StreamingResponse(
        _svc(request).stream(request, session_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/sessions/{session_id}")
async def close_session(request: Request, session_id: str) -> dict:
    session = _svc(request).get(session_id)
    project_id = session.project_id
    _svc(request).close(session_id)
    with db_session(request) as conn:
        audit.record(conn, "user", "terminal.session_closed", "terminal_session", session_id, project_id=project_id)
    return {"ok": True}
