"""Runtime configuration and data locations."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from fastapi import Request

from .. import __version__


def default_data_dir() -> Path:
    """Return the default per-user data folder (never contains secrets)."""
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else Path.home() / ".local" / "share"
    return base / "AgentHat"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 8756
    api_token: str = ""
    dev_mode: bool = False

    @property
    def db_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def projects_dir(self) -> Path:
        return self.data_dir / "projects"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def version(self) -> str:
        return __version__


def load_settings() -> Settings:
    data_dir = Path(os.environ.get("AGENTHAT_DATA_DIR") or default_data_dir())
    token = os.environ.get("AGENTHAT_API_TOKEN") or secrets.token_urlsafe(32)
    host = os.environ.get("AGENTHAT_HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("AGENTHAT_PORT", "8756"))
    except ValueError:
        port = 8756
    return Settings(
        data_dir=data_dir,
        host=host,
        port=port,
        api_token=token,
        dev_mode=os.environ.get("AGENTHAT_DEV") == "1",
    )


def get_settings(request: Request) -> Settings:
    """FastAPI dependency returning the settings stored on app state."""
    return request.app.state.settings
