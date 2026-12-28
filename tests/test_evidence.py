from __future__ import annotations

import hashlib
from pathlib import Path

from agenthat.backend.services import evidence as evidence_svc


def _project(client, auth_headers):
    return client.post("/api/projects", json={"name": "Evidence"}, headers=auth_headers).json()["id"]


def _upload(client, auth_headers, pid, name="capture.txt", data=b"hello evidence", mime="text/plain", **extra):
    form = {"project_id": pid, **extra}
    return client.post(
        "/api/evidence", data=form, files={"file": (name, data, mime)}, headers=auth_headers
    )


def test_evidence_hash_verify_preview_download(client, auth_headers):
    pid = _project(client, auth_headers)
    content = b"hello evidence"
    uploaded = _upload(client, auth_headers, pid, data=content)
    assert uploaded.status_code == 201
    item = uploaded.json()
    assert item["sha256"] == hashlib.sha256(content).hexdigest()
    assert item["size"] == len(content)
    eid = item["id"]

    verified = client.get(f"/api/evidence/{eid}/verify", headers=auth_headers).json()
    assert verified["ok"] is True
    assert verified["status"] == "verified"

    preview = client.get(f"/api/evidence/{eid}/preview", headers=auth_headers).json()
    assert preview["kind"] == "text"
    assert "hello evidence" in preview["text"]

    download = client.get(f"/api/evidence/{eid}/download", headers=auth_headers)
    assert download.status_code == 200
    assert download.content == content


def test_evidence_tamper_missing_and_delete(client, auth_headers):
    pid = _project(client, auth_headers)
    settings = client.app.state.settings
    item = _upload(client, auth_headers, pid, data=b"original").json()
    eid = item["id"]
    path: Path = settings.projects_dir / pid / item["rel_path"]
    assert path.exists()

    path.write_bytes(b"tampered")
    tampered = client.get(f"/api/evidence/{eid}/verify", headers=auth_headers).json()
    assert tampered["ok"] is False
    assert tampered["status"] == "modified"

    path.unlink()
    missing = client.get(f"/api/evidence/{eid}/verify", headers=auth_headers).json()
    assert missing["ok"] is False
    assert missing["status"] == "missing"
    preview = client.get(f"/api/evidence/{eid}/preview", headers=auth_headers).json()
    assert preview["kind"] == "missing"

    assert client.delete(f"/api/evidence/{eid}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/evidence/{eid}", headers=auth_headers).status_code == 404


def test_evidence_filename_sanitized_and_traversal_blocked(client, auth_headers):
    pid = _project(client, auth_headers)
    settings = client.app.state.settings
    item = _upload(client, auth_headers, pid, name="../../evil<script>.txt", data=b"x").json()
    assert item["filename"] == "evilscript.txt"
    resolved = (settings.projects_dir / pid / item["rel_path"]).resolve()
    assert str(resolved).startswith(str((settings.projects_dir / pid / "evidence").resolve()))

    outside = settings.projects_dir.parent / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    imported = client.post(
        "/api/evidence/import",
        json={"project_id": pid, "path": "../../outside.txt"},
        headers=auth_headers,
    )
    assert imported.status_code == 422
    assert imported.json()["error"]["code"] == "validation_error"


def test_evidence_oversized_is_rejected(client, auth_headers, monkeypatch):
    pid = _project(client, auth_headers)
    monkeypatch.setattr(evidence_svc, "MAX_EVIDENCE_BYTES", 5)
    response = _upload(client, auth_headers, pid, data=b"1234567890")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "evidence_too_large"


def test_evidence_derived_copy_and_import(client, auth_headers):
    pid = _project(client, auth_headers)
    settings = client.app.state.settings
    original = _upload(client, auth_headers, pid, data=b"raw text").json()
    derived = client.post(
        f"/api/evidence/{original['id']}/derived",
        json={"notes": "redacted copy", "text_content": "[redacted]", "filename": "redacted.txt"},
        headers=auth_headers,
    )
    assert derived.status_code == 201
    copy = derived.json()
    assert copy["kind"] == "derived"
    assert copy["derived_from"] == original["id"]
    assert copy["notes"] == "redacted copy"
    assert copy["sha256"] != original["sha256"]

    workspace = settings.projects_dir / pid / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "scan.txt").write_text("scan output", encoding="utf-8")
    imported = client.post(
        "/api/evidence/import",
        json={"project_id": pid, "path": "workspace/scan.txt"},
        headers=auth_headers,
    )
    assert imported.status_code == 201
    assert imported.json()["filename"] == "scan.txt"
