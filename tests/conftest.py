from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agenthat.backend.app import create_app
from agenthat.backend.config import Settings

TOKEN = "test-token-123"


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", api_token=TOKEN, dev_mode=True, port=8756)


@pytest.fixture()
def app(settings: Settings):
    return create_app(settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}
