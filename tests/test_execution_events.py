from __future__ import annotations

import asyncio
import json

from agenthat.backend.db import Database
from agenthat.backend.services.execution_events import ExecutionEventService


def make_service(tmp_path) -> ExecutionEventService:
    db = Database(tmp_path / "events.db")
    db.migrate()
    return ExecutionEventService(db)


class FakeRequest:
    def __init__(self, disconnect_after: int = 0) -> None:
        self.calls = 0
        self.disconnect_after = disconnect_after

    async def is_disconnected(self) -> bool:
        self.calls += 1
        return self.disconnect_after > 0 and self.calls >= self.disconnect_after


def test_emit_assigns_increasing_global_seq(tmp_path):
    svc = make_service(tmp_path)
    first = svc.emit("task.started", "Task started", task_id="tsk_1", project_id="prj_1", status="running")
    second = svc.emit("tool.started", "http_request started", task_id="tsk_1", project_id="prj_1", execution_id="run_1")
    third = svc.emit("task.created", "Other task", task_id="tsk_2", project_id="prj_2")

    assert first["seq"] < second["seq"] < third["seq"]
    assert second["execution_id"] == "run_1"
    assert set(first) >= {
        "seq",
        "id",
        "project_id",
        "task_id",
        "execution_id",
        "event_type",
        "status",
        "summary",
        "payload",
        "source",
        "timestamp",
    }
    assert svc.latest_seq() == third["seq"]


def test_list_filters_and_after_seq(tmp_path):
    svc = make_service(tmp_path)
    a = svc.emit("task.started", "A", task_id="tsk_1", project_id="prj_1")
    b = svc.emit("tool.started", "B", task_id="tsk_1", project_id="prj_1")
    c = svc.emit("tool.started", "C", task_id="tsk_2", project_id="prj_1")
    d = svc.emit("tool.started", "D", task_id="tsk_3", project_id="prj_2")

    assert [e["seq"] for e in svc.list(task_id="tsk_1")] == [a["seq"], b["seq"]]
    assert [e["seq"] for e in svc.list(project_id="prj_1")] == [a["seq"], b["seq"], c["seq"]]
    assert [e["seq"] for e in svc.list(after_seq=b["seq"])] == [c["seq"], d["seq"]]
    assert [e["seq"] for e in svc.list(after_seq=b["seq"], limit=1)] == [c["seq"]]


def test_payload_is_sanitized_and_bounded(tmp_path):
    svc = make_service(tmp_path)
    event = svc.emit(
        "tool.started",
        "Bearer abc.def.ghi started with api_key=supersecret",
        payload={
            "args": {
                "url": "https://app.example.com",
                "api_key": "top-secret-value",
                "headers": {"Authorization": "Bearer zzz.yyy", "X-Test": "ok"},
            },
            "note": "Authorization: Bearer leaked-token-123",
            "list": [{"password": "hunter2"}],
        },
        project_id="prj_1",
    )
    payload_text = json.dumps(event["payload"])
    for leaked in ("top-secret-value", "zzz.yyy", "leaked-token-123", "hunter2", "abc.def.ghi", "supersecret"):
        assert leaked not in payload_text
    assert event["payload"]["args"]["url"] == "https://app.example.com"
    assert event["payload"]["args"]["headers"]["X-Test"] == "ok"
    assert event["payload"]["args"]["api_key"] == "[redacted]"
    assert "abc.def.ghi" not in event["summary"]
    assert "supersecret" not in event["summary"]

    big = svc.emit("tool.output", "big", payload={"text": "x" * 60_000})
    assert big["payload"]["truncated"] is True
    assert len(json.dumps(big["payload"])) < 20_000


def test_stream_replays_then_follows_live_events(tmp_path):
    svc = make_service(tmp_path)
    first = svc.emit("task.started", "one", task_id="tsk_1", project_id="prj_1")
    second = svc.emit("tool.started", "two", task_id="tsk_1", project_id="prj_1")

    async def scenario():
        request = FakeRequest()
        gen = svc.stream(request, after_seq=0, project_id="prj_1")
        chunk_1 = await asyncio.wait_for(anext(gen), timeout=2)
        chunk_2 = await asyncio.wait_for(anext(gen), timeout=2)

        async def emit_later():
            await asyncio.sleep(0.05)
            svc.emit("tool.completed", "three", task_id="tsk_1", project_id="prj_1")
            svc.emit("tool.completed", "other project", task_id="tsk_9", project_id="prj_2")

        task = asyncio.create_task(emit_later())
        chunk_3 = await asyncio.wait_for(anext(gen), timeout=2)
        await task
        await gen.aclose()
        return chunk_1, chunk_2, chunk_3

    c1, c2, c3 = asyncio.run(scenario())
    assert c1.startswith(f"id: {first['seq']}\n")
    assert c2.startswith(f"id: {second['seq']}\n")
    assert "event: execution\n" in c1
    data_3 = json.loads(c3.split("data: ", 1)[1])
    assert data_3["summary"] == "three"
    assert data_3["seq"] > second["seq"]


def test_stream_after_seq_skips_replayed_events(tmp_path):
    svc = make_service(tmp_path)
    a = svc.emit("task.started", "A")
    b = svc.emit("tool.started", "B")

    async def scenario():
        request = FakeRequest()
        gen = svc.stream(request, after_seq=a["seq"])
        chunk = await asyncio.wait_for(anext(gen), timeout=2)
        await gen.aclose()
        return chunk

    chunk = asyncio.run(scenario())
    assert chunk.startswith(f"id: {b['seq']}\n")
