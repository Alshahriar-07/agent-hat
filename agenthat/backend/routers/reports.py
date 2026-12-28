"""Report routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..deps import db_session
from ..schemas import ReportGenerate, ReportReview, ReportUpdate
from ..security.auth import require_api_token
from ..services import reports as svc

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/reports")
async def list_reports(request: Request, project_id: str | None = None, limit: int = 100) -> dict:
    with db_session(request) as conn:
        return {"reports": svc.list_reports(conn, project_id=project_id, limit=limit)}


@router.post("/reports/generate", status_code=201)
async def generate_report(request: Request, body: ReportGenerate) -> dict:
    with db_session(request) as conn:
        return svc.generate(conn, body.project_id, body.finding_ids, body.title)


@router.get("/reports/{report_id}")
async def get_report(request: Request, report_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_report(conn, report_id)


@router.patch("/reports/{report_id}")
async def update_report(request: Request, report_id: str, body: ReportUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_report(conn, report_id, body.model_dump(exclude_unset=True))


@router.post("/reports/{report_id}/review")
async def review_report(request: Request, report_id: str, body: ReportReview) -> dict:
    with db_session(request) as conn:
        return svc.mark_reviewed(conn, report_id, body.reviewed)


@router.post("/reports/{report_id}/export")
async def export_report(request: Request, report_id: str, format: str = "md") -> Response:
    with db_session(request) as conn:
        filename, data, media_type = svc.export(conn, report_id, format)
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/reports/{report_id}")
async def delete_report(request: Request, report_id: str) -> dict:
    with db_session(request) as conn:
        svc.delete_report(conn, report_id)
    return {"ok": True}
