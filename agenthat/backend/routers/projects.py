"""Project, note, scope, and project activity routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from ..deps import db_session, settings_of
from ..errors import ApiError
from ..schemas import NoteCreate, NoteUpdate, ProjectCreate, ProjectUpdate, ScopeVersionCreate
from ..security.auth import require_api_token
from ..services import projects as svc
from ..services import audit
from ..utils import loads

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/projects")
async def list_projects(request: Request, include_archived: bool = True) -> dict:
    with db_session(request) as conn:
        return {"projects": svc.list_projects(conn, include_archived=include_archived)}


@router.post("/projects", status_code=201)
async def create_project(request: Request, body: ProjectCreate) -> dict:
    with db_session(request) as conn:
        return svc.create_project(conn, body.name, body.program, body.description)


@router.get("/projects/{project_id}")
async def get_project(request: Request, project_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_project(conn, project_id)


@router.patch("/projects/{project_id}")
async def update_project(request: Request, project_id: str, body: ProjectUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_project(conn, project_id, body.model_dump(exclude_unset=True))


@router.delete("/projects/{project_id}")
async def delete_project(request: Request, project_id: str, confirm: bool = Query(False)) -> dict:
    if not confirm:
        raise ApiError(400, "confirmation_required", "Deleting a project requires confirm=true.")
    with db_session(request) as conn:
        svc.delete_project(conn, project_id, settings_of(request).projects_dir)
    return {"ok": True}


@router.post("/projects/{project_id}/archive")
async def archive_project(request: Request, project_id: str, archived: bool = Query(True)) -> dict:
    with db_session(request) as conn:
        return svc.set_archived(conn, project_id, archived)


@router.get("/projects/{project_id}/notes")
async def list_notes(request: Request, project_id: str) -> dict:
    with db_session(request) as conn:
        return {"notes": svc.list_notes(conn, project_id)}


@router.post("/projects/{project_id}/notes", status_code=201)
async def create_note(request: Request, project_id: str, body: NoteCreate) -> dict:
    with db_session(request) as conn:
        return svc.create_note(conn, project_id, body.title, body.content)


@router.get("/notes/{note_id}")
async def get_note(request: Request, note_id: str) -> dict:
    with db_session(request) as conn:
        return svc.get_note(conn, note_id)


@router.patch("/notes/{note_id}")
async def update_note(request: Request, note_id: str, body: NoteUpdate) -> dict:
    with db_session(request) as conn:
        return svc.update_note(conn, note_id, body.model_dump(exclude_unset=True))


@router.delete("/notes/{note_id}")
async def delete_note(request: Request, note_id: str) -> dict:
    with db_session(request) as conn:
        svc.delete_note(conn, note_id)
    return {"ok": True}


@router.get("/projects/{project_id}/scope/versions")
async def list_scope_versions(request: Request, project_id: str) -> dict:
    with db_session(request) as conn:
        return {"versions": svc.list_scope_versions(conn, project_id), "active": svc.active_scope_rules(conn, project_id).__dict__ | {"allow": list(svc.active_scope_rules(conn, project_id).allow), "deny": list(svc.active_scope_rules(conn, project_id).deny)}}


@router.post("/projects/{project_id}/scope/versions", status_code=201)
async def create_scope_version(request: Request, project_id: str, body: ScopeVersionCreate) -> dict:
    with db_session(request) as conn:
        return svc.create_scope_version(conn, project_id, body.allow_rules, body.deny_rules, body.constraints)


@router.post("/projects/{project_id}/scope/versions/{version_id}/confirm")
async def confirm_scope_version(request: Request, project_id: str, version_id: str) -> dict:
    with db_session(request) as conn:
        return svc.confirm_scope_version(conn, project_id, version_id)


@router.get("/projects/{project_id}/activity")
async def project_activity(request: Request, project_id: str, limit: int = 100) -> dict:
    with db_session(request) as conn:
        svc.get_project(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM activity_events WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (project_id, max(1, min(limit, 500))),
        ).fetchall()
        events = [
            {
                "id": row["id"],
                "project_id": row["project_id"],
                "task_id": row["task_id"],
                "event_type": row["event_type"],
                "status": row["status"],
                "payload": loads(row["payload"], {}),
                "created_at": row["created_at"],
            }
            for row in rows
        ]
        return {"events": events, "audit": audit.list_events(conn, project_id=project_id, limit=limit)}
