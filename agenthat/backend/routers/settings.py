"""Application settings routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..schemas import SettingsUpdate
from ..security.auth import require_api_token
from ..services import audit, settings as settings_svc

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


@router.get("/settings")
async def get_settings(request: Request) -> dict:
    with db_session(request) as conn:
        return {"settings": settings_svc.get_all(conn)}


@router.put("/settings")
async def update_settings(request: Request, body: SettingsUpdate) -> dict:
    with db_session(request) as conn:
        updated = settings_svc.update_many(conn, body.values)
        audit.record(conn, "user", "settings.updated", "settings", "", metadata={"keys": sorted(body.values)})
        return {"settings": updated}
