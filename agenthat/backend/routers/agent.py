"""Agent task routes, approvals, and the SSE event stream."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ..agents.orchestrator import AgentService
from ..deps import db_session
from ..schemas import TaskApproval, TaskCreate, TaskMessageCreate
from ..security.auth import require_api_token

router = APIRouter(prefix="/api/agent", dependencies=[Depends(require_api_token)])


def _svc(request: Request) -> AgentService:
    return request.app.state.services.agent


@router.get("/tasks")
async def list_tasks(request: Request, project_id: str | None = None, limit: int = 100) -> dict:
    with db_session(request) as conn:
        return {"tasks": _svc(request).list_tasks(conn, project_id=project_id, limit=limit)}


@router.post("/tasks", status_code=201)
async def create_task(request: Request, body: TaskCreate) -> dict:
    with db_session(request) as conn:
        return _svc(request).create_task(conn, body.project_id, body.prompt, body.title)


@router.get("/tasks/{task_id}")
async def get_task(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).get_task(conn, task_id)


@router.post("/tasks/{task_id}/start")
async def start_task(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).start(conn, task_id)


@router.post("/tasks/{task_id}/pause")
async def pause_task(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).pause(conn, task_id)


@router.post("/tasks/{task_id}/resume")
async def resume_task(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).resume(conn, task_id)


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).cancel(conn, task_id)


@router.post("/tasks/{task_id}/approve")
async def approve_task(request: Request, task_id: str, body: TaskApproval) -> dict:
    with db_session(request) as conn:
        return _svc(request).approve(conn, task_id, body.step_id)


@router.post("/tasks/{task_id}/reject")
async def reject_task(request: Request, task_id: str, body: TaskApproval) -> dict:
    with db_session(request) as conn:
        return _svc(request).reject(conn, task_id, body.step_id)


@router.get("/tasks/{task_id}/messages")
async def list_task_messages(request: Request, task_id: str) -> dict:
    with db_session(request) as conn:
        return {"messages": _svc(request).list_messages(conn, task_id)}


@router.post("/tasks/{task_id}/messages", status_code=201)
async def post_task_message(request: Request, task_id: str, body: TaskMessageCreate) -> dict:
    with db_session(request) as conn:
        return _svc(request).post_message(conn, task_id, body.content)


@router.get("/tasks/{task_id}/events")
async def task_events(request: Request, task_id: str):
    with db_session(request) as conn:
        _svc(request).get_task(conn, task_id)
    return StreamingResponse(
        _svc(request).events_stream(request, task_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
