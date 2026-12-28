from __future__ import annotations


def _project(client, auth_headers):
    return client.post("/api/projects", json={"name": "Acme Bounty", "program": "Acme"}, headers=auth_headers).json()["id"]


def _finding(client, auth_headers, pid, **overrides):
    payload = {
        "project_id": pid,
        "title": "Missing CSP header",
        "severity": "medium",
        "confidence": "medium",
        "asset": "app.example.com",
        "description": "CSP header is missing on the login page.",
        "impact": "Reduced protection against XSS.",
        "remediation": "Add a strict Content-Security-Policy header.",
    }
    payload.update(overrides)
    return client.post("/api/findings", json=payload, headers=auth_headers).json()


def test_report_requires_review_and_complete_findings(client, auth_headers):
    pid = _project(client, auth_headers)
    finding = _finding(client, auth_headers, pid)
    generated = client.post("/api/reports/generate", json={"project_id": pid, "finding_ids": [finding["id"]]}, headers=auth_headers)
    assert generated.status_code == 201
    report = generated.json()
    rid = report["id"]
    assert any("not confirmed by the user" in issue for issue in report["issues"])

    export_before = client.post(f"/api/reports/{rid}/export?format=md", headers=auth_headers)
    assert export_before.status_code == 409
    assert export_before.json()["error"]["code"] == "not_reviewed"

    review_blocked = client.post(f"/api/reports/{rid}/review", json={"reviewed": True}, headers=auth_headers)
    assert review_blocked.status_code == 422
    assert review_blocked.json()["error"]["code"] == "report_incomplete"

    client.patch(f"/api/findings/{finding['id']}", json={"status": "confirmed"}, headers=auth_headers)
    refreshed = client.get(f"/api/reports/{rid}", headers=auth_headers).json()
    assert refreshed["issues"] == []

    reviewed = client.post(f"/api/reports/{rid}/review", json={"reviewed": True}, headers=auth_headers)
    assert reviewed.status_code == 200
    assert reviewed.json()["reviewed"] is True
    assert reviewed.json()["status"] == "reviewed"

    md = client.post(f"/api/reports/{rid}/export?format=md", headers=auth_headers)
    assert md.status_code == 200
    assert md.text.startswith("# ")
    assert "Missing CSP header" in md.text
    assert "Content-Security-Policy" in md.text
    assert "attachment" in md.headers["content-disposition"]

    pdf = client.post(f"/api/reports/{rid}/export?format=pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-type"].startswith("application/pdf")

    audits = client.get(f"/api/audit/events?project_id={pid}", headers=auth_headers).json()["events"]
    audit_actions = {event["action"] for event in audits}
    assert {"report.generated", "report.reviewed", "report.exported"}.issubset(audit_actions)


def test_report_validation_lists_missing_fields(client, auth_headers):
    pid = _project(client, auth_headers)
    finding = _finding(client, auth_headers, pid, remediation="", impact="", status="confirmed")
    report = client.post("/api/reports/generate", json={"project_id": pid, "finding_ids": [finding["id"]]}, headers=auth_headers).json()
    text = " ".join(report["issues"])
    assert "impact statement" in text
    assert "remediation" in text


def test_report_edit_resets_review_and_unknown_format(client, auth_headers):
    pid = _project(client, auth_headers)
    finding = _finding(client, auth_headers, pid, status="confirmed")
    report = client.post("/api/reports/generate", json={"project_id": pid, "finding_ids": [finding["id"]]}, headers=auth_headers).json()
    rid = report["id"]
    client.post(f"/api/reports/{rid}/review", json={"reviewed": True}, headers=auth_headers)
    edited = client.patch(f"/api/reports/{rid}", json={"content": report["content"] + "\n\nExtra note.\n"}, headers=auth_headers)
    assert edited.json()["reviewed"] is False
    blocked = client.post(f"/api/reports/{rid}/export?format=md", headers=auth_headers)
    assert blocked.status_code == 409

    client.post(f"/api/reports/{rid}/review", json={"reviewed": True}, headers=auth_headers)
    bad_format = client.post(f"/api/reports/{rid}/export?format=docx", headers=auth_headers)
    assert bad_format.status_code == 422


def test_report_generate_without_findings_fails(client, auth_headers):
    pid = _project(client, auth_headers)
    response = client.post("/api/reports/generate", json={"project_id": pid}, headers=auth_headers)
    assert response.status_code == 422
