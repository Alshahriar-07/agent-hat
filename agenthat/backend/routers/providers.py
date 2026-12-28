"""AI provider profile, credential, model, and assignment routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..deps import db_session
from ..schemas import (
    AssignmentsUpdate,
    CredentialSet,
    ModelDefaultsUpdate,
    ProviderCreate,
    ProviderUpdate,
)
from ..security.auth import require_api_token
from ..services.providers import ProviderService

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_token)])


def _svc(request: Request) -> ProviderService:
    return request.app.state.services.providers


@router.get("/providers")
async def list_providers(request: Request) -> dict:
    with db_session(request) as conn:
        return _svc(request).list_profiles(conn)


@router.post("/providers", status_code=201)
async def create_provider(request: Request, body: ProviderCreate) -> dict:
    with db_session(request) as conn:
        return _svc(request).create_profile(conn, body.provider_type, body.display_name, body.endpoint, body.metadata)


@router.patch("/providers/{profile_id}")
async def update_provider(request: Request, profile_id: str, body: ProviderUpdate) -> dict:
    with db_session(request) as conn:
        return _svc(request).update_profile(conn, profile_id, body.model_dump(exclude_unset=True))


@router.delete("/providers/{profile_id}")
async def delete_provider(request: Request, profile_id: str) -> dict:
    with db_session(request) as conn:
        _svc(request).delete_profile(conn, profile_id)
    return {"ok": True}


@router.put("/providers/{profile_id}/credential")
async def set_credential(request: Request, profile_id: str, body: CredentialSet) -> dict:
    with db_session(request) as conn:
        return _svc(request).set_credential(conn, profile_id, body.api_key)


@router.delete("/providers/{profile_id}/credential")
async def delete_credential(request: Request, profile_id: str) -> dict:
    with db_session(request) as conn:
        return _svc(request).delete_credential(conn, profile_id)


@router.post("/providers/{profile_id}/test")
async def test_provider(request: Request, profile_id: str) -> dict:
    with db_session(request) as conn:
        return await _svc(request).test_connection(conn, profile_id)


@router.get("/providers/{profile_id}/models")
async def provider_models(request: Request, profile_id: str) -> dict:
    with db_session(request) as conn:
        return {"models": await _svc(request).list_models(conn, profile_id)}


@router.get("/model-defaults")
async def get_model_defaults(request: Request) -> dict:
    with db_session(request) as conn:
        return _svc(request).get_defaults(conn)


@router.put("/model-defaults")
async def set_model_defaults(request: Request, body: ModelDefaultsUpdate) -> dict:
    with db_session(request) as conn:
        return _svc(request).set_defaults(conn, body.provider_profile_id, body.model)


@router.get("/model-assignments")
async def get_model_assignments(request: Request) -> dict:
    with db_session(request) as conn:
        return {"assignments": _svc(request).get_assignments(conn)}


@router.put("/model-assignments")
async def set_model_assignments(request: Request, body: AssignmentsUpdate) -> dict:
    with db_session(request) as conn:
        items = [item.model_dump() for item in body.assignments]
        return {"assignments": _svc(request).set_assignments(conn, items)}
