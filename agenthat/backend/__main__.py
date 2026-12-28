"""Backend process entry point: ``python -m agenthat.backend``."""

from __future__ import annotations

import argparse
import os
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agenthat.backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8756)
    args = parser.parse_args(argv)

    token = os.environ.get("AGENTHAT_API_TOKEN", "")
    if not token:
        print("[agenthat.backend] AGENTHAT_API_TOKEN is required.", file=sys.stderr)
        return 2

    import uvicorn

    from .app import create_app
    from .config import Settings, default_data_dir

    settings = Settings(
        data_dir=default_data_dir(),
        host=args.host,
        port=args.port,
        api_token=token,
        dev_mode=os.environ.get("AGENTHAT_DEV") == "1",
    )
    app = create_app(settings)
    config = uvicorn.Config(app, host=settings.host, port=settings.port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    app.state.request_shutdown = lambda: setattr(server, "should_exit", True)
    print(f"[agenthat.backend] listening on http://{settings.host}:{settings.port}", flush=True)
    server.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
