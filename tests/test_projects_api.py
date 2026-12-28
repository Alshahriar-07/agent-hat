from __future__ import annotations


def test_project_lifecycle(client, auth_headers):
    create = client.post("/api/projects", json={"name": "Acme Bounty", "program": "Acme"}, headers=auth_headers)
    assert create.status_code == 201
    project = create.json()
    pid = project["id"]
    assert project["status"] == "active"
    assert project["scope"] is None

    listed = client.get("/api/projects", headers=auth_headers).json()["projects"]
    assert any(p["id"] == pid for p in listed)

    patched = client.patch(f"/api/projects/{pid}", json={"description": "Updated"}, headers=auth_headers)
    assert patched.status_code == 200
    assert patched.json()["description"] == "Updated"

    archived = client.post(f"/api/projects/{pid}/archive", headers=auth_headers)
    assert archived.json()["status"] == "archived"

    no_confirm = client.delete(f"/api/projects/{pid}", headers=auth_headers)
    assert no_confirm.status_code == 400
    assert no_confirm.json()["error"]["code"] == "confirmation_required"

    deleted = client.delete(f"/api/projects/{pid}?confirm=true", headers=auth_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{pid}", headers=auth_headers).status_code == 404


def test_scope_version_confirm_and_audit(client, auth_headers):
    pid = client.post("/api/projects", json={"name": "Scope Test"}, headers=auth_headers).json()["id"]

    bad = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": ["not a host!"], "deny_rules": []},
        headers=auth_headers,
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"

    created = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": ["*.example.com", "api.example.org"], "deny_rules": ["admin.example.com"]},
        headers=auth_headers,
    )
    assert created.status_code == 201
    version = created.json()
    assert version["version"] == 1
    assert version["confirmed"] is False

    confirmed = client.post(
        f"/api/projects/{pid}/scope/versions/{version['id']}/confirm", headers=auth_headers
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["confirmed"] is True

    project = client.get(f"/api/projects/{pid}", headers=auth_headers).json()
    assert project["scope"]["confirmed"] is True
    assert project["scope"]["version"] == 1

    audits = client.get(f"/api/audit/events?project_id={pid}", headers=auth_headers).json()["events"]
    actions = [a["action"] for a in audits]
    assert "project.created" in actions
    assert "scope.created" in actions
    assert "scope.confirmed" in actions


def test_notes_crud(client, auth_headers):
    pid = client.post("/api/projects", json={"name": "Notes"}, headers=auth_headers).json()["id"]
    note = client.post(f"/api/projects/{pid}/notes", json={"title": "Creds context", "content": "No secrets here"}, headers=auth_headers)
    assert note.status_code == 201
    nid = note.json()["id"]

    updated = client.patch(f"/api/notes/{nid}", json={"content": "Updated note"}, headers=auth_headers)
    assert updated.json()["content"] == "Updated note"

    listed = client.get(f"/api/projects/{pid}/notes", headers=auth_headers).json()["notes"]
    assert len(listed) == 1

    assert client.delete(f"/api/notes/{nid}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/projects/{pid}/notes", headers=auth_headers).json()["notes"] == []


def test_settings_reject_read_only_keys(client, auth_headers):
    ok = client.put("/api/settings", json={"values": {"general.density": "comfortable"}}, headers=auth_headers)
    assert ok.status_code == 200
    assert ok.json()["settings"]["general.density"] == "comfortable"

    blocked = client.put("/api/settings", json={"values": {"security.approval_mode": "off"}}, headers=auth_headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "read_only_setting"
