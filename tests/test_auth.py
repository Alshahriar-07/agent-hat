from __future__ import annotations


def test_health_is_open(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_token_required_on_api_not_health(client):
    response = client.get("/api/system/info")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_wrong_token_is_401(client):
    response = client.get("/api/system/info", headers={"Authorization": "Bearer wrong"})
    assert response.status_code == 401


def test_valid_token_gets_system_info(client, auth_headers):
    response = client.get("/api/system/info", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "AgentHat"
    assert body["dev_mode"] is True
