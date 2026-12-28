"""API routers. Routers are registered here so app.py stays small."""

from __future__ import annotations

from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    from .audit import router as audit_router
    from .projects import router as projects_router
    from .providers import router as providers_router
    from .settings import router as settings_router

    for router in (projects_router, audit_router, settings_router, providers_router):
        app.include_router(router)
