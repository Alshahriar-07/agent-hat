from __future__ import annotations

import time

import httpx

from agenthat.backend.providers.base import ProviderError
from tests.agent_fakes import PLAN, FakeAdapter, create_task, make_project, setup_model, wait_for


async def test_agent_full_task_flow(client, auth_headers):
    adapter = FakeAdapter(
        [
            PLAN,
            '{"tool":"http_request","arguments":{"url":"https://app.example.com/"}}',
            '{"final":"Home page returned HTTP 200."}',
        ]
    )
    svc, _ = setup_model(client, adapter, auth_headers)
    svc.broker.transport = httpx.MockTransport(
        lambda req: httpx.Response(200, text="<html>welcome</html>", headers={"content-type": "text/html"})
    )
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    assert task["state"] == "draft"

    started = client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    assert started.status_code == 200
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed", final
    assert final["error"] is None
    states = [step["state"] for step in final["steps"]]
    assert states == ["completed", "skipped", "skipped"]
    assert final["steps"][0]["tool_name"] == "http_request"

    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    types = [event["event_type"] for event in events]
    assert "task.started" in types
    assert "task.plan_ready" in types
    assert "tool.completed" in types
    assert "task.completed" in types
    completed = next(event for event in events if event["event_type"] == "task.completed")
    assert "HTTP 200" in completed["payload"]["summary"]


async def test_agent_denies_out_of_scope_tool(client, auth_headers):
    adapter = FakeAdapter(
        [
            PLAN,
            '{"tool":"http_request","arguments":{"url":"https://evil.test/"}}',
            '{"final":"Blocked by policy as expected."}',
        ]
    )
    svc, _ = setup_model(client, adapter, auth_headers)
    called = {"n": 0}

    async def fake_dispatch(**kwargs):
        called["n"] += 1
        return {}

    svc.broker._dispatch = fake_dispatch  # type: ignore[method-assign]
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"
    assert called["n"] == 0
    assert final["steps"][0]["state"] == "denied"

    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    denied = [event for event in events if event["event_type"] == "tool.denied"]
    assert denied and denied[0]["payload"]["code"] == "out_of_scope"
    audits = client.get(f"/api/audit/events?project_id={pid}", headers=auth_headers).json()["events"]
    assert any(event["action"] == "tool.denied" and event["decision"] == "deny" for event in audits)


async def test_provider_error_marks_task_failed(client, auth_headers):
    adapter = FakeAdapter([ProviderError("invalid_credential", "Provider rejected the credential (HTTP 401).")])
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "failed"
    assert "rejected the credential" in final["error"]
    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    failed = [event for event in events if event["event_type"] == "task.failed"]
    assert failed and failed[0]["payload"]["code"] == "invalid_credential"


async def test_retryable_provider_error_is_retried(client, auth_headers):
    adapter = FakeAdapter(
        [ProviderError("provider_unavailable", "temporary outage", retryable=True), PLAN, '{"final":"Recovered."}']
    )
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"
    assert len(adapter.requests) == 3


async def test_no_model_configured_fails_cleanly(client, auth_headers):
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "failed"
    assert "configured" in final["error"].lower()


async def test_cancel_stops_task(client, auth_headers):
    adapter = FakeAdapter([PLAN, {"sleep": 5.0, "text": '{"final":"too late"}'}])
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    wait_for(client, auth_headers, task["id"], {"running"})
    cancelled = client.post(f"/api/agent/tasks/{task['id']}/cancel", headers=auth_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["state"] == "cancelled"
    time.sleep(0.3)
    refreshed = client.get(f"/api/agent/tasks/{task['id']}", headers=auth_headers).json()
    assert refreshed["state"] == "cancelled"
    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    assert any(event["event_type"] == "task.cancelled" for event in events)
    assert not any(event["event_type"] == "task.completed" for event in events)


async def test_pause_and_resume(client, auth_headers):
    adapter = FakeAdapter(
        [
            PLAN,
            {
                "sleep": 0.3,
                "tool_calls": [{"id": "c1", "name": "http_request", "arguments": {"url": "https://app.example.com/"}}],
            },
            {"sleep": 0.6, "text": '{"final":"Finished after resume."}'},
        ]
    )
    svc, _ = setup_model(client, adapter, auth_headers)
    svc.broker.transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    deadline = time.time() + 8.0
    while time.time() < deadline:
        current = client.get(f"/api/agent/tasks/{task['id']}", headers=auth_headers).json()
        if current["state"] == "running" and current["steps"] and current["steps"][0]["state"] == "completed":
            break
        time.sleep(0.02)
    else:
        raise AssertionError("Tool step did not complete in time")
    paused = client.post(f"/api/agent/tasks/{task['id']}/pause", headers=auth_headers)
    assert paused.status_code == 200
    paused_task = wait_for(client, auth_headers, task["id"], {"paused"})
    assert paused_task["steps"][0]["state"] == "completed"

    resumed = client.post(f"/api/agent/tasks/{task['id']}/resume", headers=auth_headers)
    assert resumed.status_code == 200
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"
    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    types = [event["event_type"] for event in events]
    assert "task.paused" in types
    assert "task.resumed" in types
    assert "task.completed" in types


async def test_recovery_marks_interrupted_tasks_failed(client, auth_headers):
    pid = make_project(client, auth_headers)
    svc = client.app.state.services
    task = create_task(client, auth_headers, pid)
    conn = svc.db.connect()
    try:
        conn.execute("UPDATE agent_tasks SET state = 'running' WHERE id = ?", (task["id"],))
        conn.execute(
            "INSERT INTO task_steps (id, task_id, sequence, label, state, tool_name, created_at, updated_at) "
            "VALUES ('stp_x', ?, 1, 'http_request', 'running', 'http_request', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')",
            (task["id"],),
        )
        conn.execute(
            "INSERT INTO tool_runs (id, task_id, step_id, project_id, tool_name, args, policy_decision, state, created_at) "
            "VALUES ('run_x', ?, 'stp_x', ?, 'http_request', '{}', 'allowed', 'running', '2026-01-01T00:00:00+00:00')",
            (task["id"], pid),
        )
        conn.commit()
    finally:
        conn.close()

    recovered = svc.agent.recover_interrupted()
    assert recovered == 1
    refreshed = client.get(f"/api/agent/tasks/{task['id']}", headers=auth_headers).json()
    assert refreshed["state"] == "failed"
    assert refreshed["error"] == "Interrupted by restart"
    assert refreshed["steps"][0]["state"] == "failed"
    conn = svc.db.connect()
    try:
        run = conn.execute("SELECT state FROM tool_runs WHERE id = 'run_x'").fetchone()
        assert run["state"] == "failed"
    finally:
        conn.close()
    events = client.get(f"/api/projects/{pid}/activity", headers=auth_headers).json()["events"]
    assert any(event["event_type"] == "task.failed" for event in events)
