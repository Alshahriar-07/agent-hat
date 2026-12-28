"""API routers. Routers are registered here so app.py stays small."""

from __future__ import annotations

from fastapi import FastAPI


def register_routers(app: FastAPI) -> None:
    from .agent import router as agent_router
    from .audit import router as audit_router
    from .browser import router as browser_router
    from .events import router as events_router
    from .evidence import router as evidence_router
    from .findings import router as findings_router
    from .observations import router as observations_router
    from .projects import router as projects_router
    from .providers import router as providers_router
    from .reports import router as reports_router
    from .settings import router as settings_router
    from .terminal import router as terminal_router
    from .tools import router as tools_router

    for router in (
        projects_router,
        audit_router,
        settings_router,
        providers_router,
        tools_router,
        agent_router,
        observations_router,
        findings_router,
        evidence_router,
        reports_router,
        terminal_router,
        browser_router,
        events_router,
    ):
        app.include_router(router)
