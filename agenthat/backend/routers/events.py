"""Global execution event stream and list routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ..security.auth import require_api_token
from ..services.execution_events import ExecutionEventService, MAX_LIMIT

router = APIRouter(prefix="/api/events", dependencies=[Depends(require_api_token)])


def _svc(request: Request) -> ExecutionEventService:
    return request.app.state.services.execution


@router.get("")
async def list_events(
    request: Request,
    after_seq: int = 0,
    project_id: str | None = None,
    task_id: str | None = None,
    limit: int = 500,
) -> dict:
    events = _svc(request).list(
        after_seq,
        project_id=project_id or None,
        task_id=task_id or None,
        limit=max(1, min(limit, MAX_LIMIT)),
    )
    last_seq = events[-1]["seq"] if events else max(0, after_seq)
    return {"events": events, "last_seq": last_seq, "latest_seq": _svc(request).latest_seq()}


@router.get("/stream")
async def stream_events(
    request: Request,
    after_seq: int = 0,
    project_id: str | None = None,
    task_id: str | None = None,
):
    header = request.headers.get("last-event-id")
    if after_seq == 0 and header and header.strip().isdigit():
        after_seq = int(header.strip())
    return StreamingResponse(
        _svc(request).stream(
            request,
            after_seq=after_seq,
            project_id=project_id or None,
            task_id=task_id or None,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
