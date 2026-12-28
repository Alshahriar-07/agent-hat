from __future__ import annotations

import asyncio
import time


def _project(client, auth_headers):
    return client.post("/api/projects", json={"name": "Terminal"}, headers=auth_headers).json()["id"]


async def test_terminal_service_command_roundtrip(client, auth_headers):
    pid = _project(client, auth_headers)
    svc = client.app.state.services.terminal
    conn = client.app.state.db.connect()
    try:
        info = svc.create(conn, pid, "cmd", 100, 30)
    finally:
        conn.close()
    session_id = info["id"]
    assert info["mode"] in {"pty", "pipe"}
    session = svc.get(session_id)

    svc.write(session_id, "echo agenthat-hello\r\n")
    collected = b""
    deadline = time.monotonic() + 12.0
    while time.monotonic() < deadline and b"agenthat-hello" not in collected:
        try:
            chunk = await asyncio.wait_for(session.queue.get(), timeout=1.0)
        except asyncio.TimeoutError:
            continue
        if chunk is None:
            break
        collected += chunk
    assert b"agenthat-hello" in collected, f"Terminal output was: {collected[:500]!r}"
    svc.close(session_id)
    assert session.status == "closed"


def test_terminal_session_api_lifecycle(client, auth_headers):
    pid = _project(client, auth_headers)
    created = client.post("/api/terminal/sessions", json={"project_id": pid, "shell": "cmd"}, headers=auth_headers)
    assert created.status_code == 201
    info = created.json()
    sid = info["id"]
    assert info["shell"] == "cmd"
    assert info["project_id"] == pid

    listed = client.get(f"/api/terminal/sessions?project_id={pid}", headers=auth_headers).json()["sessions"]
    assert any(session["id"] == sid for session in listed)

    sent = client.post(f"/api/terminal/sessions/{sid}/input", json={"data": "echo api-check\r\n"}, headers=auth_headers)
    assert sent.status_code == 200

    closed = client.delete(f"/api/terminal/sessions/{sid}", headers=auth_headers)
    assert closed.status_code == 200
    remaining = client.get(f"/api/terminal/sessions?project_id={pid}", headers=auth_headers).json()["sessions"]
    assert all(session["id"] != sid for session in remaining)

    assert client.post("/api/terminal/sessions", json={"project_id": pid, "shell": "bash"}, headers=auth_headers).status_code == 422
    assert client.post("/api/terminal/sessions/trm_missing/input", json={"data": "x"}, headers=auth_headers).status_code == 404
    assert client.get("/api/terminal/sessions/trm_missing/stream", headers=auth_headers).status_code == 404


def test_terminal_requires_auth(client):
    assert client.get("/api/terminal/sessions").status_code == 401
