from __future__ import annotations

from pathlib import Path

from agenthat.backend.config import Settings, default_data_dir, load_settings


def test_load_settings_defaults_to_localappdata(tmp_path, monkeypatch):
    local = tmp_path / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.delenv("AGENTHAT_DATA_DIR", raising=False)
    monkeypatch.delenv("AGENTHAT_API_TOKEN", raising=False)
    settings = load_settings()
    assert settings.data_dir == local / "AgentHat"
    assert settings.api_token
    assert len(settings.api_token) >= 32


def test_load_settings_reads_env(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTHAT_DATA_DIR", str(tmp_path / "custom"))
    monkeypatch.setenv("AGENTHAT_API_TOKEN", "fixed-token")
    monkeypatch.setenv("AGENTHAT_PORT", "9001")
    settings = load_settings()
    assert settings.data_dir == tmp_path / "custom"
    assert settings.api_token == "fixed-token"
    assert settings.port == 9001


def test_settings_paths(tmp_path):
    settings = Settings(data_dir=tmp_path / "d", api_token="t")
    assert settings.db_path == tmp_path / "d" / "app.db"
    assert settings.projects_dir == tmp_path / "d" / "projects"
    assert default_data_dir().name == "AgentHat"
