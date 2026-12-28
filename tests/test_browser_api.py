from __future__ import annotations


def _project(client, auth_headers):
    pid = client.post("/api/projects", json={"name": "Browser"}, headers=auth_headers).json()["id"]
    version = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": ["*.example.com"], "deny_rules": []},
        headers=auth_headers,
    ).json()
    client.post(f"/api/projects/{pid}/scope/versions/{version['id']}/confirm", headers=auth_headers)
    return pid


def test_browser_session_history_and_observation(client, auth_headers):
    pid = _project(client, auth_headers)
    session = client.post("/api/browser/sessions", json={"project_id": pid}, headers=auth_headers)
    assert session.status_code == 201
    sid = session.json()["id"]
    assert session.json()["url"] == "about:blank"

    updated = client.patch(
        f"/api/browser/sessions/{sid}",
        json={"url": "https://app.example.com/login", "title": "Login"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["url"] == "https://app.example.com/login"

    history = client.post(
        f"/api/browser/sessions/{sid}/history",
        json={"url": "https://app.example.com/admin", "title": "Admin"},
        headers=auth_headers,
    )
    assert history.status_code == 201
    listed = client.get(f"/api/browser/sessions/{sid}/history", headers=auth_headers).json()["history"]
    assert len(listed) == 1 and listed[0]["url"] == "https://app.example.com/admin"

    observation = client.post(
        f"/api/browser/sessions/{sid}/save-observation",
        json={"summary": "Login page with username field"},
        headers=auth_headers,
    )
    assert observation.status_code == 201
    obs = observation.json()
    assert obs["source"] == "browser"
    assert obs["scope_status"] == "in_scope"
    assert obs["target"] == "https://app.example.com/admin"
    assert obs["data"]["url"] == "https://app.example.com/admin"

    closed = client.post(f"/api/browser/sessions/{sid}/close", headers=auth_headers)
    assert closed.json()["status"] == "closed"
    sessions = client.get(f"/api/browser/sessions?project_id={pid}", headers=auth_headers).json()["sessions"]
    assert len(sessions) == 1


def test_browser_rejects_dangerous_urls(client, auth_headers):
    pid = _project(client, auth_headers)
    sid = client.post("/api/browser/sessions", json={"project_id": pid}, headers=auth_headers).json()["id"]
    for bad in ["javascript:alert(1)", "file:///C:/Windows/win.ini", "data:text/html,<h1>x</h1>", "https://user:pass@example.com/"]:
        response = client.patch(f"/api/browser/sessions/{sid}", json={"url": bad}, headers=auth_headers)
        assert response.status_code == 422, bad
    history_bad = client.post(
        f"/api/browser/sessions/{sid}/history", json={"url": "javascript:alert(1)"}, headers=auth_headers
    )
    assert history_bad.status_code == 422
    assert client.post("/api/browser/sessions", json={"project_id": "prj_missing"}, headers=auth_headers).status_code == 404
