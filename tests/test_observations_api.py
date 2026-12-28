from __future__ import annotations


def _project(client, auth_headers):
    return client.post("/api/projects", json={"name": "Obs"}, headers=auth_headers).json()["id"]


def test_observation_scope_labels(client, auth_headers):
    pid = _project(client, auth_headers)
    version = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": ["*.example.com"], "deny_rules": []},
        headers=auth_headers,
    ).json()
    client.post(f"/api/projects/{pid}/scope/versions/{version['id']}/confirm", headers=auth_headers)

    in_scope = client.post(
        "/api/observations",
        json={"project_id": pid, "title": "App login", "target": "app.example.com"},
        headers=auth_headers,
    ).json()
    assert in_scope["scope_status"] == "in_scope"

    out_scope = client.post(
        "/api/observations",
        json={"project_id": pid, "title": "Other host", "target": "other.test"},
        headers=auth_headers,
    ).json()
    assert out_scope["scope_status"] == "out_of_scope"

    no_target = client.post(
        "/api/observations", json={"project_id": pid, "title": "General note"}, headers=auth_headers
    ).json()
    assert no_target["scope_status"] == "not_applicable"


def test_observation_crud_and_import(client, auth_headers):
    pid = _project(client, auth_headers)
    created = client.post(
        "/api/observations",
        json={"project_id": pid, "title": "Headers", "summary": "Checked", "data": {"server": "nginx"}},
        headers=auth_headers,
    )
    assert created.status_code == 201
    oid = created.json()["id"]

    updated = client.patch(f"/api/observations/{oid}", json={"summary": "Updated summary"}, headers=auth_headers)
    assert updated.json()["summary"] == "Updated summary"

    imported = client.post(
        "/api/observations/import",
        json={
            "project_id": pid,
            "observations": [
                {"title": "Imported one", "target": "a.example.com", "source": "import"},
                {"title": "Imported two"},
            ],
        },
        headers=auth_headers,
    )
    assert imported.status_code == 201
    assert len(imported.json()["observations"]) == 2

    listed = client.get(f"/api/observations?project_id={pid}", headers=auth_headers).json()["observations"]
    assert len(listed) == 3

    assert client.delete(f"/api/observations/{oid}", headers=auth_headers).status_code == 200
    remaining = client.get(f"/api/observations?project_id={pid}", headers=auth_headers).json()["observations"]
    assert len(remaining) == 2
    assert client.get("/api/observations", headers=auth_headers).status_code == 200
    assert client.post("/api/observations/import", json={"project_id": pid, "observations": [{"title": ""}]}, headers=auth_headers).status_code == 422
