from __future__ import annotations

import pytest

from agenthat.backend.errors import ApiError
from agenthat.backend.services import findings as findings_svc


def _project(client, auth_headers):
    return client.post("/api/projects", json={"name": "Findings"}, headers=auth_headers).json()["id"]


def test_finding_create_confirm_and_audit(client, auth_headers):
    pid = _project(client, auth_headers)
    created = client.post(
        "/api/findings",
        json={
            "project_id": pid,
            "title": "Missing CSP",
            "severity": "medium",
            "confidence": "medium",
            "asset": "app.example.com",
            "description": "CSP header absent",
            "impact": "XSS mitigation reduced",
            "remediation": "Add Content-Security-Policy",
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    finding = created.json()
    assert finding["status"] == "draft"
    fid = finding["id"]

    confirmed = client.patch(f"/api/findings/{fid}", json={"status": "confirmed"}, headers=auth_headers)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["status_label"] == "Confirmed by User"

    audits = client.get(f"/api/audit/events?project_id={pid}", headers=auth_headers).json()["events"]
    status_events = [event for event in audits if event["action"] == "finding.status_changed"]
    assert status_events and status_events[0]["metadata"]["to"] == "confirmed"


def test_invalid_enums_are_rejected(client, auth_headers):
    pid = _project(client, auth_headers)
    bad_severity = client.post(
        "/api/findings", json={"project_id": pid, "title": "Bad", "severity": "urgent"}, headers=auth_headers
    )
    assert bad_severity.status_code == 422
    find = client.post("/api/findings", json={"project_id": pid, "title": "Good"}, headers=auth_headers).json()
    bad_status = client.patch(f"/api/findings/{find['id']}", json={"status": "made_up"}, headers=auth_headers)
    assert bad_status.status_code == 422


def test_ai_actor_cannot_confirm_finding(client, auth_headers):
    pid = _project(client, auth_headers)
    svc = client.app.state.services
    with svc.db.connect() as conn:
        draft = findings_svc.create_finding(
            conn, pid, {"title": "AI draft", "description": "x"}, actor="agent"
        )
        assert draft["status"] == "draft"
        with pytest.raises(ApiError) as info:
            findings_svc.update_finding(conn, draft["id"], {"status": "confirmed"}, actor="agent")
        assert info.value.status == 403
        assert info.value.code == "user_action_required"
        with pytest.raises(ApiError) as info2:
            findings_svc.create_finding(conn, pid, {"title": "Self confirm", "status": "confirmed"}, actor="agent")
        assert info2.value.code == "user_action_required"
        # Agent may move to needs_review
        reviewed = findings_svc.update_finding(conn, draft["id"], {"status": "needs_review"}, actor="agent")
        assert reviewed["status"] == "needs_review"
        # The user can confirm after review
        confirmed = findings_svc.update_finding(conn, draft["id"], {"status": "confirmed"}, actor="user")
        assert confirmed["status"] == "confirmed"


def test_finding_filters_and_delete(client, auth_headers):
    pid = _project(client, auth_headers)
    client.post("/api/findings", json={"project_id": pid, "title": "Low one", "severity": "low"}, headers=auth_headers)
    client.post("/api/findings", json={"project_id": pid, "title": "High one", "severity": "high"}, headers=auth_headers)
    high = client.get(f"/api/findings?project_id={pid}&severity=high", headers=auth_headers).json()["findings"]
    assert len(high) == 1 and high[0]["title"] == "High one"
    fid = high[0]["id"]
    assert client.delete(f"/api/findings/{fid}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/findings/{fid}", headers=auth_headers).status_code == 404
