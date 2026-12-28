from __future__ import annotations

from tests.agent_fakes import PLAN, FakeAdapter, create_task, make_project, setup_model, wait_for

ENABLED = [
    "http_request",
    "dns_lookup",
    "save_observation",
    "create_finding_draft",
    "update_note",
    "run_external_tool",
]


def _prepare_approval(client, auth_headers, monkeypatch, final_text='{"final":"Scan complete."}'):
    adapter = FakeAdapter(
        [
            PLAN,
            {
                "tool_calls": [
                    {"id": "c1", "name": "run_external_tool", "arguments": {"tool": "nmap", "target": "app.example.com"}}
                ]
            },
            final_text,
        ]
    )
    svc, _ = setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    client.put(f"/api/projects/{pid}/tools", json={"enabled": ENABLED}, headers=auth_headers)
    import agenthat.backend.services.broker as broker_mod

    monkeypatch.setattr(
        broker_mod, "detect_tool", lambda binary: {"installed": True, "path": f"C:/{binary}.exe", "version": "1"}
    )

    async def fake_dispatch(**kwargs):
        return {"exit_code": 0, "timed_out": False, "stdout": "80/tcp open http", "stderr": "", "truncated": False}

    svc.broker._dispatch = fake_dispatch  # type: ignore[method-assign]
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    waiting = wait_for(client, auth_headers, task["id"], {"waiting_approval", "failed", "completed"})
    return svc, adapter, pid, task, waiting


async def test_approval_required_then_approved(client, auth_headers, monkeypatch):
    svc, adapter, pid, task, waiting = _prepare_approval(client, auth_headers, monkeypatch)
    assert waiting["state"] == "waiting_approval"
    pending = waiting["pending_approval"]
    assert pending is not None
    assert pending["tool_name"] == "run_external_tool"
    assert pending["step_id"] == waiting["steps"][0]["id"]

    # While waiting, the task is blocked and no result exists yet.
    assert waiting["steps"][0]["state"] == "waiting_approval"

    approved = client.post(
        f"/api/agent/tasks/{task['id']}/approve", json={"step_id": pending["step_id"]}, headers=auth_headers
    )
    assert approved.status_code == 200
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"
    assert final["steps"][0]["state"] == "completed"
    assert len(adapter.requests) == 3

    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    types = [event["event_type"] for event in events]
    assert "task.waiting_approval" in types
    assert "tool.approved" in types
    assert "tool.completed" in types
    assert "task.completed" in types
    audits = client.get(f"/api/audit/events?project_id={pid}", headers=auth_headers).json()["events"]
    approvals = [event for event in audits if event["action"] == "agent.approval"]
    assert approvals and approvals[0]["decision"] == "allow"


async def test_approval_rejected_continues_without_execution(client, auth_headers, monkeypatch):
    svc, adapter, pid, task, waiting = _prepare_approval(client, auth_headers, monkeypatch)
    pending = waiting["pending_approval"]
    executed = {"n": 0}
    original = svc.broker._dispatch

    async def counting_dispatch(**kwargs):
        executed["n"] += 1
        return await original(**kwargs)

    svc.broker._dispatch = counting_dispatch  # type: ignore[method-assign]

    rejected = client.post(
        f"/api/agent/tasks/{task['id']}/reject", json={"step_id": pending["step_id"]}, headers=auth_headers
    )
    assert rejected.status_code == 200
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"
    assert executed["n"] == 0
    assert final["steps"][0]["state"] == "rejected"
    assert len(adapter.requests) == 3

    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    types = [event["event_type"] for event in events]
    assert "tool.rejected" in types
    assert "tool.approved" not in types
    assert "tool.completed" not in types

    conn = svc.db.connect()
    try:
        run = conn.execute("SELECT state FROM tool_runs WHERE task_id = ?", (task["id"],)).fetchone()
        assert run["state"] == "rejected"
    finally:
        conn.close()


async def test_approval_for_wrong_step_is_rejected(client, auth_headers, monkeypatch):
    svc, adapter, pid, task, waiting = _prepare_approval(client, auth_headers, monkeypatch)
    response = client.post(
        f"/api/agent/tasks/{task['id']}/approve", json={"step_id": "stp_wrong"}, headers=auth_headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_pending_approval"
    # Clean up: cancel the task
    cancelled = client.post(f"/api/agent/tasks/{task['id']}/cancel", headers=auth_headers)
    assert cancelled.json()["state"] == "cancelled"
