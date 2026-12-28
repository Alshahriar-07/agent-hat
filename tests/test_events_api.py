from __future__ import annotations

import asyncio
import json

from starlette.requests import Request

from agenthat.backend.routers.events import stream_events


def _make_request(app, headers: dict[str, str] | None = None) -> Request:
    raw_headers = [(key.lower().encode("latin-1"), value.encode("latin-1")) for key, value in (headers or {}).items()]
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/events/stream",
        "headers": raw_headers,
        "query_string": b"",
        "app": app,
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    return Request(scope, receive=receive)


def test_events_routes_require_token(client):
    assert client.get("/api/events").status_code == 401
    assert client.get("/api/events/stream").status_code == 401
    assert client.post("/api/agent/tasks/tsk_x/messages", json={"content": "hi"}).status_code == 401


def test_events_list_returns_emitted_events(client, auth_headers):
    execution = client.app.state.services.execution
    first = execution.emit("task.started", "Task started", task_id="tsk_1", project_id="prj_1")
    second = execution.emit("tool.started", "Tool started", task_id="tsk_1", project_id="prj_1", execution_id="run_9")

    response = client.get("/api/events", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert [event["seq"] for event in data["events"]] == [first["seq"], second["seq"]]
    assert data["last_seq"] == second["seq"]
    assert data["latest_seq"] >= second["seq"]

    filtered = client.get(
        "/api/events", params={"after_seq": first["seq"], "task_id": "tsk_1"}, headers=auth_headers
    ).json()
    assert [event["id"] for event in filtered["events"]] == [second["id"]]

    empty = client.get("/api/events", params={"task_id": "tsk_missing"}, headers=auth_headers).json()
    assert empty["events"] == []
    assert empty["last_seq"] == 0


def test_stream_endpoint_replays_and_honors_last_event_id(client, auth_headers):
    execution = client.app.state.services.execution
    first = execution.emit("task.started", "one", task_id="tsk_1", project_id="prj_1")
    second = execution.emit("task.completed", "two", task_id="tsk_1", project_id="prj_1")
    app = client.app

    async def collect(after_seq: int, headers: dict[str, str] | None = None, stop_after: int = 2) -> list[str]:
        response = await stream_events(
            _make_request(app, headers), after_seq=after_seq, project_id=None, task_id="tsk_1"
        )
        assert response.media_type == "text/event-stream"
        chunks: list[str] = []
        iterator = response.body_iterator
        try:
            for _ in range(stop_after):
                chunks.append(await asyncio.wait_for(anext(iterator), timeout=2))
        finally:
            await iterator.aclose()
        return chunks

    replay = asyncio.run(collect(0))
    assert replay[0].startswith(f"id: {first['seq']}\n")
    assert replay[1].startswith(f"id: {second['seq']}\n")
    data = json.loads(replay[1].split("data: ", 1)[1])
    assert data["event_type"] == "task.completed"

    via_header = asyncio.run(collect(0, headers={"Last-Event-ID": str(first["seq"])}, stop_after=1))
    assert via_header[0].startswith(f"id: {second['seq']}\n")

    via_query = asyncio.run(collect(second["seq"], stop_after=1))
    assert via_query[0] == ": ping\n\n"
