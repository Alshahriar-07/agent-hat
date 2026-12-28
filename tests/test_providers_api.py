from __future__ import annotations

import json

import httpx

from agenthat.backend.security.vault import MemoryVault

SECRET = "sk-super-secret-value"


def _configure(client, handler):
    svc = client.app.state.services.providers
    vault = MemoryVault()
    svc.vault = vault
    svc.transport = httpx.MockTransport(handler)
    return svc, vault


async def test_provider_profile_credential_and_status(client, auth_headers):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"id": "gpt-test"}]})

    svc, vault = _configure(client, handler)
    created = client.post(
        "/api/providers",
        json={"provider_type": "openai", "display_name": "Work"},
        headers=auth_headers,
    )
    assert created.status_code == 201
    profile = created.json()
    pid = profile["id"]
    assert profile["has_credential"] is False
    assert profile["endpoint"] == "https://api.openai.com/v1"

    saved = client.put(f"/api/providers/{pid}/credential", json={"api_key": SECRET}, headers=auth_headers)
    assert saved.status_code == 200
    assert saved.json()["has_credential"] is True
    assert vault.get(f"provider:{pid}") == SECRET

    listing = client.get("/api/providers", headers=auth_headers)
    assert listing.status_code == 200
    text = listing.text
    assert SECRET not in text
    assert "credential_ref" not in text
    assert listing.json()["profiles"][0]["has_credential"] is True

    tested = client.post(f"/api/providers/{pid}/test", headers=auth_headers)
    assert tested.status_code == 200
    result = tested.json()
    assert result["ok"] is True
    assert result["code"] == "ok"
    assert result["models_count"] == 1

    models = client.get(f"/api/providers/{pid}/models", headers=auth_headers)
    assert models.status_code == 200
    assert models.json()["models"] == [{"id": "gpt-test", "label": "gpt-test"}]

    after = client.get("/api/providers", headers=auth_headers).json()["profiles"][0]
    assert after["last_test_status"] == "ok"

    deleted = client.delete(f"/api/providers/{pid}", headers=auth_headers)
    assert deleted.status_code == 200
    assert vault.get(f"provider:{pid}") is None


async def test_missing_and_invalid_credential(client, auth_headers):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    svc, _ = _configure(client, handler)
    pid = client.post("/api/providers", json={"provider_type": "anthropic"}, headers=auth_headers).json()["id"]

    missing = client.post(f"/api/providers/{pid}/test", headers=auth_headers).json()
    assert missing["ok"] is False
    assert missing["code"] == "missing_credential"

    client.put(f"/api/providers/{pid}/credential", json={"api_key": "bad-key"}, headers=auth_headers)
    invalid = client.post(f"/api/providers/{pid}/test", headers=auth_headers).json()
    assert invalid["ok"] is False
    assert invalid["code"] == "invalid_credential"

    models = client.get(f"/api/providers/{pid}/models", headers=auth_headers)
    assert models.status_code == 400
    assert models.json()["error"]["code"] == "invalid_credential"


async def test_provider_outage_and_bad_endpoint(client, auth_headers):
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    _configure(client, handler)
    pid = client.post("/api/providers", json={"provider_type": "ollama"}, headers=auth_headers).json()["id"]
    result = client.post(f"/api/providers/{pid}/test", headers=auth_headers).json()
    assert result["ok"] is False
    assert result["code"] == "provider_unavailable"

    bad = client.post("/api/providers", json={"provider_type": "custom", "endpoint": ""}, headers=auth_headers)
    assert bad.status_code == 422
    bad2 = client.post(
        "/api/providers", json={"provider_type": "custom", "endpoint": "ftp://example.com"}, headers=auth_headers
    )
    assert bad2.status_code == 422


async def test_model_defaults_and_role_assignments(client, auth_headers):
    svc, _ = _configure(client, lambda req: httpx.Response(200, json={"data": []}))
    pid = client.post("/api/providers", json={"provider_type": "ollama"}, headers=auth_headers).json()["id"]

    defaults = client.put(
        "/api/model-defaults", json={"provider_profile_id": pid, "model": "qwen3:4b"}, headers=auth_headers
    )
    assert defaults.status_code == 200
    assert client.get("/api/model-defaults", headers=auth_headers).json()["model"] == "qwen3:4b"

    assigned = client.put(
        "/api/model-assignments",
        json={
            "assignments": [
                {"role": "main", "provider_profile_id": pid, "model_id": "qwen3:4b", "settings": {"temperature": 0.2}},
                {"role": "researcher", "provider_profile_id": pid, "model_id": "", "settings": {}},
            ]
        },
        headers=auth_headers,
    )
    assert assigned.status_code == 200
    roles = {item["role"]: item for item in assigned.json()["assignments"]}
    assert roles["main"]["model_id"] == "qwen3:4b"
    assert roles["researcher"]["model_id"] == ""

    bad = client.put(
        "/api/model-assignments", json={"assignments": [{"role": "unknown"}]}, headers=auth_headers
    )
    assert bad.status_code == 422

    with svc.db.connect() as conn:
        resolved_main = svc.resolve_role(conn, "main")
        resolved_researcher = svc.resolve_role_or_default(conn, "researcher")
    assert resolved_main["model"] == "qwen3:4b"
    assert resolved_main["params"]["temperature"] == 0.2
    assert resolved_researcher["model"] == "qwen3:4b"

    events = client.get("/api/audit/events", headers=auth_headers).json()["events"]
    text = json.dumps(events)
    assert SECRET not in text
