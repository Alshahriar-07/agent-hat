from __future__ import annotations

from tests.agent_fakes import PLAN, FakeAdapter, create_task, make_project, setup_model, wait_for


async def test_sse_event_stream_replays_history_and_ends(client, auth_headers):
    adapter = FakeAdapter([PLAN, '{"final":"No tools needed."}'])
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    wait_for(client, auth_headers, task["id"], {"completed"})

    chunks: list[str] = []
    with client.stream("GET", f"/api/agent/tasks/{task['id']}/events", headers=auth_headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        for chunk in response.iter_text():
            chunks.append(chunk)
    body = "".join(chunks)
    assert "event: activity" in body
    assert "task.started" in body
    assert "task.plan_ready" in body
    assert "task.completed" in body
    order = [body.find(name) for name in ("task.started", "task.plan_ready", "task.completed")]
    assert order == sorted(order)


def test_event_stream_requires_auth(client, auth_headers):
    adapter = FakeAdapter([PLAN, '{"final":"Done."}'])
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    response = client.get(f"/api/agent/tasks/{task['id']}/events")
    assert response.status_code == 401


async def test_save_observation_create_finding_then_complete(client, auth_headers):
    adapter = FakeAdapter(
        [
            PLAN,
            {
                "tool_calls": [
                    {
                        "id": "c1",
                        "name": "save_observation",
                        "arguments": {
                            "title": "Missing security header",
                            "summary": "No CSP header on home page",
                            "target": "app.example.com",
                        },
                    }
                ]
            },
            {
                "tool_calls": [
                    {
                        "id": "c2",
                        "name": "create_finding_draft",
                        "arguments": {
                            "title": "Missing CSP",
                            "severity": "low",
                            "confidence": "medium",
                            "asset": "app.example.com",
                            "description": "CSP header missing",
                        },
                    }
                ]
            },
            '{"final":"Saved observation and draft finding."}',
        ]
    )
    setup_model(client, adapter, auth_headers)
    pid = make_project(client, auth_headers)
    task = create_task(client, auth_headers, pid)
    client.post(f"/api/agent/tasks/{task['id']}/start", headers=auth_headers)
    final = wait_for(client, auth_headers, task["id"], {"completed", "failed"})
    assert final["state"] == "completed"

    findings = client.get(f"/api/findings?project_id={pid}", headers=auth_headers).json()["findings"]
    assert len(findings) == 1
    assert findings[0]["status"] == "draft"
    assert findings[0]["task_id"] == task["id"]
    observations = client.get(f"/api/observations?project_id={pid}", headers=auth_headers).json()["observations"]
    assert len(observations) == 1
    assert observations[0]["source"] == "agent"
