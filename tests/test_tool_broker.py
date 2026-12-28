from __future__ import annotations

import httpx
import pytest

from agenthat.backend.services.broker import ApprovalRequired, PolicyDenied, ToolBroker, ToolRequest


def make_project(client, auth_headers, allow=("*.example.com",), deny=()):
    pid = client.post("/api/projects", json={"name": "Broker Test"}, headers=auth_headers).json()["id"]
    version = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": list(allow), "deny_rules": list(deny)},
        headers=auth_headers,
    ).json()
    client.post(f"/api/projects/{pid}/scope/versions/{version['id']}/confirm", headers=auth_headers)
    return pid


async def test_denied_request_never_reaches_executor(client, auth_headers):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)

    called = {"n": 0}

    async def fake_dispatch(**kwargs):
        called["n"] += 1
        return {}

    broker._dispatch = fake_dispatch  # type: ignore[method-assign]
    with pytest.raises(PolicyDenied) as info:
        await broker.execute(
            project_id=pid, task_id=None, step_id=None, request=ToolRequest("http_request", {"url": "https://evil.test/"})
        )
    assert called["n"] == 0
    assert info.value.decision.code == "out_of_scope"


async def test_disabled_tool_is_denied(client, auth_headers):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)
    response = client.put(f"/api/projects/{pid}/tools", json={"enabled": []}, headers=auth_headers)
    assert response.status_code == 200
    with pytest.raises(PolicyDenied) as info:
        await broker.execute(
            project_id=pid,
            task_id=None,
            step_id=None,
            request=ToolRequest("http_request", {"url": "https://app.example.com/"}),
        )
    assert info.value.decision.code == "tool_disabled"


async def test_unknown_tool_is_denied(client, auth_headers):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)
    with pytest.raises(PolicyDenied) as info:
        await broker.execute(project_id=pid, task_id=None, step_id=None, request=ToolRequest("nope", {}))
    assert info.value.decision.code == "unknown_tool"


async def test_http_request_executes_with_mock_transport(client, auth_headers):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>login</html>", headers={"content-type": "text/html", "server": "test"})

    broker.transport = httpx.MockTransport(handler)
    result = await broker.execute(
        project_id=pid,
        task_id=None,
        step_id=None,
        request=ToolRequest("http_request", {"url": "https://app.example.com/login"}),
    )
    assert result.ok is True
    assert result.output["status"] == 200
    assert "login" in result.output["body_preview"]


async def test_external_tool_requires_approval_then_runs(client, auth_headers, monkeypatch):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)
    resp = client.put(
        f"/api/projects/{pid}/tools",
        json={
            "enabled": [
                "http_request",
                "dns_lookup",
                "save_observation",
                "create_finding_draft",
                "update_note",
                "run_external_tool",
            ]
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200

    import agenthat.backend.services.broker as broker_mod

    monkeypatch.setattr(
        broker_mod, "detect_tool", lambda binary: {"installed": True, "path": f"C:/{binary}.exe", "version": "1"}
    )

    request = ToolRequest("run_external_tool", {"tool": "nmap", "target": "app.example.com"})
    with pytest.raises(ApprovalRequired) as info:
        await broker.execute(project_id=pid, task_id=None, step_id=None, request=request)
    run_id = info.value.run_id

    async def fake_dispatch(**kwargs):
        return {"exit_code": 0, "stdout": "80/tcp open http", "stderr": "", "timed_out": False}

    broker._dispatch = fake_dispatch  # type: ignore[method-assign]
    result = await broker.execute(
        project_id=pid, task_id=None, step_id=None, request=request, approval_given=True, reuse_run_id=run_id
    )
    assert result.ok is True
    assert result.output["exit_code"] == 0
    assert result.approval_given is True


async def test_out_of_scope_external_tool_is_denied_before_approval(client, auth_headers, monkeypatch):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)
    client.put(
        f"/api/projects/{pid}/tools",
        json={"enabled": ["run_external_tool"]},
        headers=auth_headers,
    )
    import agenthat.backend.services.broker as broker_mod

    monkeypatch.setattr(broker_mod, "detect_tool", lambda binary: {"installed": True, "path": "x", "version": "1"})
    with pytest.raises(PolicyDenied) as info:
        await broker.execute(
            project_id=pid,
            task_id=None,
            step_id=None,
            request=ToolRequest("run_external_tool", {"tool": "nmap", "target": "other.test"}),
        )
    assert info.value.decision.code == "out_of_scope"


async def test_save_observation_and_finding_draft(client, auth_headers):
    broker: ToolBroker = client.app.state.services.broker
    pid = make_project(client, auth_headers)

    obs = await broker.execute(
        project_id=pid,
        task_id=None,
        step_id=None,
        request=ToolRequest(
            "save_observation", {"title": "Login page", "summary": "Found login", "target": "app.example.com"}
        ),
    )
    assert obs.ok and obs.output["scope_status"] == "in_scope"

    finding = await broker.execute(
        project_id=pid,
        task_id=None,
        step_id=None,
        request=ToolRequest(
            "create_finding_draft",
            {"title": "Weak header", "severity": "medium", "description": "Missing CSP", "asset": "app.example.com"},
        ),
    )
    assert finding.ok
    assert finding.output["status"] == "draft"
