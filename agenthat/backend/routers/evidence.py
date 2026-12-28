"""Evidence routes: upload, import, verify, preview, derived copies, download."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import Response

from ..deps import db_session, settings_of
from ..errors import ApiError, validation_error
from ..schemas import EvidenceDerived, EvidenceImport
from ..security.auth import require_api_token
from ..security.paths import PathTraversalError, safe_join
from ..services import evidence as svc

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


def _execution(request: Request):
    return request.app.state.services.execution


@router.get("/evidence")
async def list_evidence(
    request: Request,
    project_id: str | None = None,
    finding_id: str | None = None,
    kind: str | None = None,
    limit: int = 300,
) -> dict:
    with db_session(request) as conn:
        return {
            "evidence": svc.list_evidence(conn, project_id=project_id, finding_id=finding_id, kind=kind, limit=limit)
        }


@router.post("/evidence", status_code=201)
async def upload_evidence(
    request: Request,
    project_id: str = Form(...),
    file: UploadFile = File(...),
    finding_id: str | None = Form(None),
    source: str = Form("manual"),
    notes: str = Form(""),
) -> dict:
    content = await file.read(svc.MAX_EVIDENCE_BYTES + 1)
    if len(content) > svc.MAX_EVIDENCE_BYTES:
        raise ApiError(413, "evidence_too_large", "Evidence file exceeds the 50 MB limit.")
    with db_session(request) as conn:
        return svc.ingest(
            conn,
            settings_of(request),
            project_id,
            filename=file.filename or "evidence.bin",
            content=content,
            mime=file.content_type,
            source=source,
            finding_id=finding_id or None,
            notes=notes,
            execution=_execution(request),
        )


@router.post("/evidence/import", status_code=201)
async def import_evidence(request: Request, body: EvidenceImport) -> dict:
    settings = settings_of(request)
    with db_session(request) as conn:
        from ..services.projects import get_project

        get_project(conn, body.project_id)
        try:
            base = safe_join(settings.projects_dir, body.project_id)
            rel = body.path.replace("\\", "/").lstrip("/")
            file_path = safe_join(base, *[part for part in rel.split("/") if part])
        except (PathTraversalError, ValueError) as exc:
            raise validation_error("File path must stay inside the project folder.") from exc
        if not file_path.exists() or not file_path.is_file():
            raise ApiError(404, "not_found", f"File not found in the project folder: {body.path}")
        if file_path.stat().st_size > svc.MAX_EVIDENCE_BYTES:
            raise ApiError(413, "evidence_too_large", "Evidence file exceeds the 50 MB limit.")
        content = Path(file_path).read_bytes()
        return svc.ingest(
            conn,
            settings,
            body.project_id,
            filename=file_path.name,
            content=content,
            source=body.source,
            finding_id=body.finding_id,
            notes=body.notes,
            execution=_execution(request),
        )


@router.get("/evidence/{evidence_id}")
async def get_evidence(request: Request, evidence_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_evidence(conn, evidence_id)


@router.get("/evidence/{evidence_id}/verify")
async def verify_evidence(request: Request, evidence_id: str) -> dict:
    with db_session(request) as conn:
        return svc.verify(conn, settings_of(request), evidence_id)


@router.get("/evidence/{evidence_id}/preview")
async def preview_evidence(request: Request, evidence_id: str) -> dict:
    with db_session(request) as conn:
        return svc.preview(conn, settings_of(request), evidence_id)


@router.get("/evidence/{evidence_id}/download")
async def download_evidence(request: Request, evidence_id: str) -> Response:
    with db_session(request) as conn:
        item = svc.get_evidence(conn, evidence_id)
        content = svc.read_bytes(settings_of(request), item)
    return Response(
        content=content,
        media_type=item["mime"],
        headers={"Content-Disposition": f'attachment; filename="{item["filename"]}"'},
    )


@router.post("/evidence/{evidence_id}/derived", status_code=201)
async def create_derived_evidence(request: Request, evidence_id: str, body: EvidenceDerived) -> dict:
    with db_session(request) as conn:
        return svc.create_derived(
            conn,
            settings_of(request),
            evidence_id,
            notes=body.notes,
            filename=body.filename,
            text_content=body.text_content,
            execution=_execution(request),
        )


@router.delete("/evidence/{evidence_id}")
async def delete_evidence(request: Request, evidence_id: str) -> dict:
    with db_session(request) as conn:
        svc.delete_evidence(conn, settings_of(request), evidence_id)
    return {"ok": True}
