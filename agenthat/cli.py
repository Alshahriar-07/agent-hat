"""Command line entry point for ``python -m agenthat``."""

from __future__ import annotations

import argparse
import os
import secrets
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agenthat",
        description="AgentHat development launcher. Starts the backend and the Tauri desktop window.",
    )
    parser.add_argument("--port", type=int, default=None, help="Backend port (default: next free port from 8756).")
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="Run only the FastAPI backend (for backend development).",
    )
    parser.add_argument(
        "--no-launch",
        action="store_true",
        help="Start the backend and wait without launching Tauri.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.backend_only:
        import uvicorn

        from .backend.app import create_app
        from .backend.config import Settings, default_data_dir

        token = os.environ.get("AGENTHAT_API_TOKEN") or secrets.token_urlsafe(32)
        port = args.port or 8756
        settings = Settings(
            data_dir=default_data_dir(),
            host="127.0.0.1",
            port=port,
            api_token=token,
            dev_mode=True,
        )
        app = create_app(settings)
        server = uvicorn.Server(
            uvicorn.Config(app, host=settings.host, port=settings.port, log_level="info", access_log=False)
        )
        app.state.request_shutdown = lambda: setattr(server, "should_exit", True)
        print(f"[agenthat] backend-only mode on http://{settings.host}:{settings.port}")
        print(f"[agenthat] AGENTHAT_API_TOKEN={token}", file=sys.stderr)
        server.run()
        return 0

    from .launcher.dev import run

    return run(port=args.port, no_launch=args.no_launch)
