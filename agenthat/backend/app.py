"""FastAPI application factory."""

from __future__ import annotations

import sys
import traceback
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import __version__
from .config import Settings, load_settings
from .db import Database
from .errors import ApiError
from .security.auth import require_api_token
from .services.container import init_services, shutdown_services

ALLOWED_ORIGINS = [
    "http://localhost:1420",
    "http://127.0.0.1:1420",
    "tauri://localhost",
    "https://tauri.localhost",
]


def _install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content=exc.envelope())

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        code = {404: "not_found", 405: "method_not_allowed", 401: "unauthorized", 403: "forbidden"}.get(
            exc.status_code, "http_error"
        )
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": code, "message": message}})

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Internal server error."}},
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = resolved
        app.state.request_shutdown = None
        resolved.data_dir.mkdir(parents=True, exist_ok=True)
        resolved.projects_dir.mkdir(parents=True, exist_ok=True)
        resolved.logs_dir.mkdir(parents=True, exist_ok=True)
        db = Database(resolved.db_path)
        db.migrate()
        app.state.db = db
        init_services(app)
        try:
            yield
        finally:
            shutdown_services(app)

    app = FastAPI(
        title="AgentHat",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = resolved
    app.state.request_shutdown = None

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    _install_exception_handlers(app)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "name": "AgentHat", "version": __version__}

    @app.get("/api/system/info", dependencies=[Depends(require_api_token)])
    async def system_info(request: Request) -> dict:
        cfg: Settings = request.app.state.settings
        return {
            "name": "AgentHat",
            "version": __version__,
            "data_dir": str(cfg.data_dir),
            "dev_mode": cfg.dev_mode,
        }

    @app.post("/api/system/shutdown", dependencies=[Depends(require_api_token)])
    async def system_shutdown(request: Request) -> dict:
        callback = request.app.state.request_shutdown
        if callback is not None:
            callback()
            return {"ok": True, "shutdown": True}
        return {"ok": True, "shutdown": False}

    from .routers import register_routers

    register_routers(app)

    return app
