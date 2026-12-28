"""Agent task orchestrator: planning, tool loop, approvals, pause/resume/cancel, events."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

from ..config import Settings
from ..db import Database
from ..errors import ApiError, not_found
from ..providers.base import ChatMessage, ChatRequest, ProviderAdapter, ProviderError
from ..services import audit, projects as projects_svc
from ..services.broker import (
    ApprovalRequired,
    PolicyDenied,
    ToolBroker,
    ToolRequest,
    enabled_tools_for_project,
)
from ..services.events import EventBus
from ..services.execution_events import ExecutionEventService
from ..services.providers import ProviderService
from ..tools.registry import get_spec, model_tool_schemas
from ..utils import dumps, loads, new_id, utcnow
from . import prompts

TERMINAL_STATES = {"completed", "failed", "cancelled"}
TERMINAL_EVENTS = {"task.completed", "task.failed", "task.cancelled"}
MAX_TURNS = 12

# Legacy activity event -> typed execution event name and default status.
TYPED_EVENT_MAP = {
    "task.started": ("task.started", "running"),
    "task.plan_ready": ("task.plan_ready", "running"),
    "task.waiting_approval": ("approval.requested", "waiting"),
    "task.paused": ("task.paused", "waiting"),
    "task.resumed": ("task.resumed", "running"),
    "task.completed": ("task.completed", "success"),
    "task.failed": ("task.failed", "failed"),
    "task.cancelled": ("task.cancelled", "failed"),
    "tool.approved": ("tool.approved", "success"),
    "tool.rejected": ("tool.rejected", "denied"),
    "tool.denied": ("tool.denied", "denied"),
}


def _typed_summary(event_type: str, payload: dict[str, Any]) -> str:
    if event_type == "task.started":
        return "Task started"
    if event_type == "task.plan_ready":
        steps = payload.get("steps") or []
        return f"Plan ready: {len(steps)} step(s)"
    if event_type == "task.waiting_approval":
        return f"Approval requested: {payload.get('tool_name') or 'tool'}"
    if event_type == "task.paused":
        return "Task paused"
    if event_type == "task.resumed":
        return "Task resumed"
    if event_type == "task.completed":
        summary = str(payload.get("summary") or "").strip()
        return "Task completed" + (f": {summary[:160]}" if summary else "")
    if event_type == "task.failed":
        return "Task failed: " + str(payload.get("message") or "error")[:200]
    if event_type == "task.cancelled":
        return "Task cancelled"
    if event_type == "tool.approved":
        return f"Approval granted: {payload.get('tool_name') or 'tool'}"
    if event_type == "tool.rejected":
        return f"Approval rejected: {payload.get('tool_name') or 'tool'}"
    if event_type == "tool.denied":
        return f"Denied by policy: {payload.get('tool_name') or 'tool'} ({payload.get('code') or 'denied'})"
    return event_type


@dataclass
class TaskControl:
    pause_requested: bool = False
    resume_gate: asyncio.Event = field(default_factory=asyncio.Event)
    cancel_requested: bool = False
    pending_step_id: str | None = None
    pending_run_id: str | None = None
    approval_event: asyncio.Event = field(default_factory=asyncio.Event)
    approval_result: str | None = None
    loop_task: asyncio.Task | None = None

    def __post_init__(self) -> None:
        self.resume_gate.set()


def _step_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "task_id": row["task_id"],
        "sequence": row["sequence"],
        "label": row["label"],
        "state": row["state"],
        "tool_name": row["tool_name"],
        "tool_args": loads(row["tool_args"], None),
        "result": loads(row["result"], None),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _event_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "task_id": row["task_id"],
        "event_type": row["event_type"],
        "status": row["status"],
        "payload": loads(row["payload"], {}),
        "created_at": row["created_at"],
    }


class AgentService:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        providers: ProviderService,
        broker: ToolBroker,
        execution: ExecutionEventService | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.providers = providers
        self.broker = broker
        self.execution = execution
        self.bus = EventBus()
        self._controls: dict[str, TaskControl] = {}
        self.retry_delay = 1.0

    # --- persistence helpers ---------------------------------------------

    def _get_row(self, conn: sqlite3.Connection, task_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM agent_tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise not_found("Task", task_id)
        return row

    def _task_dict(self, conn: sqlite3.Connection, row: sqlite3.Row, with_steps: bool = True) -> dict[str, Any]:
        steps: list[dict[str, Any]] = []
        pending_approval = None
        if with_steps:
            steps = [
                _step_dict(step)
                for step in conn.execute(
                    "SELECT * FROM task_steps WHERE task_id = ? ORDER BY sequence ASC, rowid ASC", (row["id"],)
                ).fetchall()
            ]
            waiting = next((step for step in steps if step["state"] == "waiting_approval"), None)
            if waiting is not None:
                run = conn.execute(
                    "SELECT * FROM tool_runs WHERE step_id = ? AND state = 'pending_approval' ORDER BY created_at DESC LIMIT 1",
                    (waiting["id"],),
                ).fetchone()
                pending_approval = {
                    "step_id": waiting["id"],
                    "tool_name": waiting["tool_name"],
                    "args": waiting["tool_args"] or {},
                    "reason": run["error"] if run is not None and run["error"] else "Approval required.",
                }
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "scope_version_id": row["scope_version_id"],
            "title": row["title"],
            "prompt": row["prompt"],
            "state": row["state"],
            "error": row["error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "finished_at": row["finished_at"],
            "steps": steps,
            "pending_approval": pending_approval,
        }

    def list_tasks(self, conn: sqlite3.Connection, project_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 500))
        if project_id:
            rows = conn.execute(
                "SELECT * FROM agent_tasks WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM agent_tasks ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._task_dict(conn, row, with_steps=True) for row in rows]

    def get_task(self, conn: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        return self._task_dict(conn, self._get_row(conn, task_id))

    def create_task(self, conn: sqlite3.Connection, project_id: str, prompt: str, title: str = "") -> dict[str, Any]:
        project = projects_svc.get_project(conn, project_id)
        text = (prompt or "").strip()
        if not text:
            raise ApiError(422, "validation_error", "Task prompt is required.")
        if len(text) > 8000:
            raise ApiError(422, "validation_error", "Task prompt is too long (max 8000 characters).")
        scope = projects_svc.active_scope_rules(conn, project_id)
        now = utcnow()
        task_id = new_id("tsk")
        task_title = (title or "").strip() or (text[:70] + ("..." if len(text) > 70 else ""))
        conn.execute(
            "INSERT INTO agent_tasks (id, project_id, scope_version_id, title, prompt, state, error, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, 'draft', NULL, ?, ?)",
            (task_id, project_id, scope.scope_version_id, task_title, text, now, now),
        )
        conn.commit()
        audit.record(
            conn,
            "user",
            "agent.task_created",
            "agent_task",
            task_id,
            project_id=project_id,
            metadata={"project": project["name"]},
        )
        self._typed(
            "task.created",
            f"Task created: {task_title}",
            payload={"title": task_title, "prompt_preview": text[:300], "state": "draft"},
            task_id=task_id,
            project_id=project_id,
            status="info",
            source="user",
        )
        return self.get_task(conn, task_id)

    # --- lifecycle controls ----------------------------------------------

    def start(self, conn: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        if row["state"] != "draft":
            raise ApiError(409, "invalid_state", f"Task cannot start from state '{row['state']}'.")
        control = TaskControl()
        self._controls[task_id] = control
        now = utcnow()
        conn.execute("UPDATE agent_tasks SET state = 'planning', error = NULL, updated_at = ? WHERE id = ?", (now, task_id))
        conn.commit()
        self._emit(task_id, row["project_id"], "task.started", "planning", {"message": "Task started."})
        control.loop_task = asyncio.create_task(self._run(task_id))
        return self._task_dict(conn, self._get_row(conn, task_id))

    def pause(self, conn: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        control = self._controls.get(task_id)
        if control is None or row["state"] in TERMINAL_STATES or row["state"] == "paused":
            raise ApiError(409, "task_not_running", "Task is not running.")
        control.pause_requested = True
        audit.record(conn, "user", "agent.pause_requested", "agent_task", task_id, project_id=row["project_id"])
        return self.get_task(conn, task_id)

    def resume(self, conn: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        control = self._controls.get(task_id)
        if row["state"] != "paused" or control is None:
            raise ApiError(409, "task_not_paused", "Task is not paused.")
        control.pause_requested = False
        control.resume_gate.set()
        audit.record(conn, "user", "agent.resumed", "agent_task", task_id, project_id=row["project_id"])
        return self.get_task(conn, task_id)

    def cancel(self, conn: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        if row["state"] in TERMINAL_STATES:
            return self.get_task(conn, row)
        control = self._controls.get(task_id)
        if control is not None:
            control.cancel_requested = True
            control.resume_gate.set()
            control.approval_event.set()
            self._controls.pop(task_id, None)
            if control.loop_task is not None and not control.loop_task.done():
                control.loop_task.cancel()
        self._finish_by_id(task_id, "cancelled", None, "task.cancelled", {"message": "Cancelled by user."})
        audit.record(conn, "user", "agent.cancelled", "agent_task", task_id, project_id=row["project_id"])
        return self._task_dict(conn, self._get_row(conn, task_id))

    def _respond_approval(self, conn: sqlite3.Connection, task_id: str, step_id: str, approved: bool) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        control = self._controls.get(task_id)
        if control is None or control.pending_step_id != step_id or row["state"] != "waiting_approval":
            raise ApiError(409, "no_pending_approval", "There is no pending approval for this step.")
        control.approval_result = "approved" if approved else "rejected"
        control.approval_event.set()
        audit.record(
            conn,
            "user",
            "agent.approval",
            "agent_task",
            task_id,
            decision="allow" if approved else "deny",
            project_id=row["project_id"],
            metadata={"step_id": step_id},
        )
        return self._task_dict(conn, row)

    def approve(self, conn: sqlite3.Connection, task_id: str, step_id: str) -> dict[str, Any]:
        return self._respond_approval(conn, task_id, step_id, True)

    def reject(self, conn: sqlite3.Connection, task_id: str, step_id: str) -> dict[str, Any]:
        return self._respond_approval(conn, task_id, step_id, False)

    # --- events ----------------------------------------------------------

    def _emit(self, task_id: str, project_id: str | None, event_type: str, status: str | None, payload: dict[str, Any]) -> dict[str, Any]:
        event = {
            "id": new_id("evt"),
            "project_id": project_id,
            "task_id": task_id,
            "event_type": event_type,
            "status": status,
            "payload": payload or {},
            "created_at": utcnow(),
        }
        conn = self.db.connect()
        try:
            conn.execute(
                "INSERT INTO activity_events (id, project_id, task_id, event_type, status, payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (event["id"], project_id, task_id, event_type, status, dumps(event["payload"]), event["created_at"]),
            )
            conn.commit()
        finally:
            conn.close()
        self.bus.publish(task_id, event)
        mapped = TYPED_EVENT_MAP.get(event_type)
        if mapped is not None and self.execution is not None:
            typed, typed_status = mapped
            typed_payload = dict(payload or {})
            run_id = typed_payload.get("run_id")
            if event_type == "tool.approved" and run_id is None and self._controls.get(task_id) is not None:
                run_id = self._controls[task_id].pending_run_id
            try:
                self.execution.emit(
                    typed,
                    _typed_summary(event_type, typed_payload),
                    payload=typed_payload,
                    task_id=task_id,
                    project_id=project_id,
                    status=typed_status,
                    execution_id=str(run_id) if run_id else None,
                    source="agent",
                )
            except Exception:  # noqa: BLE001 - live events must never break the task loop
                pass
        return event

    def _typed(
        self,
        event_type: str,
        summary: str,
        *,
        payload: dict[str, Any],
        task_id: str | None,
        project_id: str | None,
        status: str = "info",
        execution_id: str | None = None,
        source: str = "agent",
    ) -> None:
        if self.execution is None:
            return
        try:
            self.execution.emit(
                event_type,
                summary,
                payload=payload,
                task_id=task_id,
                project_id=project_id,
                status=status,
                execution_id=execution_id,
                source=source,
            )
        except Exception:  # noqa: BLE001 - live events must never break the task loop
            pass

    # --- steering messages ------------------------------------------------

    def post_message(self, conn: sqlite3.Connection, task_id: str, content: str) -> dict[str, Any]:
        row = self._get_row(conn, task_id)
        text = (content or "").strip()
        if not text:
            raise ApiError(422, "validation_error", "Message content is required.")
        if len(text) > 4000:
            raise ApiError(422, "validation_error", "Message is too long (max 4000 characters).")
        if row["state"] in TERMINAL_STATES:
            raise ApiError(409, "task_finished", "This task has finished. Create a new task to continue.")
        message_id = new_id("msg")
        now = utcnow()
        conn.execute(
            "INSERT INTO task_messages (id, task_id, content, state, created_at) VALUES (?, ?, ?, 'queued', ?)",
            (message_id, task_id, text, now),
        )
        conn.commit()
        audit.record(
            conn,
            "user",
            "agent.message_queued",
            "agent_task",
            task_id,
            project_id=row["project_id"],
            metadata={"message_id": message_id, "task_state": row["state"]},
        )
        self._typed(
            "agent.message",
            f"User message queued: {text[:160]}",
            payload={
                "message_id": message_id,
                "role": "user",
                "content": text,
                "delivered": False,
                "task_state": row["state"],
            },
            task_id=task_id,
            project_id=row["project_id"],
            status="info",
            source="user",
        )
        return {
            "id": message_id,
            "task_id": task_id,
            "content": text,
            "state": "queued",
            "created_at": now,
            "delivered_at": None,
        }

    def list_messages(self, conn: sqlite3.Connection, task_id: str) -> list[dict[str, Any]]:
        self._get_row(conn, task_id)
        rows = conn.execute(
            "SELECT * FROM task_messages WHERE task_id = ? ORDER BY created_at ASC, rowid ASC", (task_id,)
        ).fetchall()
        return [
            {
                "id": row["id"],
                "task_id": row["task_id"],
                "content": row["content"],
                "state": row["state"],
                "created_at": row["created_at"],
                "delivered_at": row["delivered_at"],
            }
            for row in rows
        ]

    def _drain_messages(self, task_id: str) -> list[str]:
        conn = self.db.connect()
        try:
            rows = conn.execute(
                "SELECT id, content FROM task_messages WHERE task_id = ? AND state = 'queued' ORDER BY created_at ASC, rowid ASC",
                (task_id,),
            ).fetchall()
            if not rows:
                return []
            now = utcnow()
            for row in rows:
                conn.execute(
                    "UPDATE task_messages SET state = 'delivered', delivered_at = ? WHERE id = ? AND state = 'queued'",
                    (now, row["id"]),
                )
            conn.commit()
            return [str(row["content"]) for row in rows]
        finally:
            conn.close()

    def _deliver_messages(self, task_id: str, project_id: str, contents: list[str]) -> list[ChatMessage]:
        turns: list[ChatMessage] = []
        for content in contents:
            turns.append(ChatMessage(role="user", content=content))
            self._typed(
                "agent.message",
                f"User message delivered: {content[:160]}",
                payload={"role": "user", "content": content, "delivered": True},
                task_id=task_id,
                project_id=project_id,
                status="info",
                source="user",
            )
        return turns

    async def events_stream(self, request: Any, task_id: str) -> AsyncIterator[str]:
        conn = self.db.connect()
        try:
            self._get_row(conn, task_id)
            rows = conn.execute(
                "SELECT * FROM activity_events WHERE task_id = ? ORDER BY created_at ASC, rowid ASC", (task_id,)
            ).fetchall()
            existing = [_event_dict(row) for row in rows]
        finally:
            conn.close()
        queue = self.bus.subscribe(task_id)
        seen = {event["id"] for event in existing}
        try:
            for event in existing:
                yield f"event: activity\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event["event_type"] in TERMINAL_EVENTS:
                    return
            while True:
                if await request.is_disconnected():
                    return
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if event["id"] in seen:
                    continue
                seen.add(event["id"])
                yield f"event: activity\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event["event_type"] in TERMINAL_EVENTS:
                    return
        finally:
            self.bus.unsubscribe(task_id, queue)

    # --- state helpers ---------------------------------------------------

    def _set_task_state(self, task_id: str, state: str) -> None:
        conn = self.db.connect()
        try:
            conn.execute(
                "UPDATE agent_tasks SET state = ?, updated_at = ? WHERE id = ? AND state NOT IN ('completed','failed','cancelled')",
                (state, utcnow(), task_id),
            )
            conn.commit()
        finally:
            conn.close()

    def _set_step_state(self, step_id: str, state: str, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        conn = self.db.connect()
        try:
            if result is not None:
                conn.execute(
                    "UPDATE task_steps SET state = ?, result = ?, updated_at = ? WHERE id = ?",
                    (state, dumps(error or result), utcnow(), step_id),
                )
            else:
                conn.execute("UPDATE task_steps SET state = ?, updated_at = ? WHERE id = ?", (state, utcnow(), step_id))
            conn.commit()
        finally:
            conn.close()

    def _claim_step(self, task_id: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        conn = self.db.connect()
        try:
            row = conn.execute(
                "SELECT * FROM task_steps WHERE task_id = ? AND state = 'pending' ORDER BY sequence ASC LIMIT 1",
                (task_id,),
            ).fetchone()
            now = utcnow()
            if row is None:
                max_row = conn.execute(
                    "SELECT COALESCE(MAX(sequence), 0) AS m FROM task_steps WHERE task_id = ?", (task_id,)
                ).fetchone()
                sequence = int(max_row["m"]) + 1
                step_id = new_id("stp")
                hint = str(args.get("url") or args.get("host") or args.get("target") or args.get("title") or "").strip()
                label = f"{tool_name}: {hint}" if hint else f"Use {tool_name}"
                label = label[:120]
                conn.execute(
                    "INSERT INTO task_steps (id, task_id, sequence, label, state, tool_name, tool_args, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, 'running', ?, ?, ?, ?)",
                    (step_id, task_id, sequence, label, tool_name, dumps(args), now, now),
                )
                step = {"id": step_id, "sequence": sequence, "label": label}
            else:
                step = {"id": row["id"], "sequence": row["sequence"], "label": row["label"]}
                conn.execute(
                    "UPDATE task_steps SET state = 'running', tool_name = ?, tool_args = ?, updated_at = ? WHERE id = ?",
                    (tool_name, dumps(args), now, step["id"]),
                )
            conn.commit()
            return step
        finally:
            conn.close()

    def _mark_pending_steps_skipped(self, task_id: str) -> None:
        conn = self.db.connect()
        try:
            conn.execute(
                "UPDATE task_steps SET state = 'skipped', updated_at = ? WHERE task_id = ? AND state = 'pending'",
                (utcnow(), task_id),
            )
            conn.commit()
        finally:
            conn.close()

    def _finish_by_id(self, task_id: str, state: str, error: str | None, event_type: str, payload: dict[str, Any]) -> None:
        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM agent_tasks WHERE id = ?", (task_id,)).fetchone()
            if row is None or row["state"] in TERMINAL_STATES:
                return
            now = utcnow()
            conn.execute(
                "UPDATE agent_tasks SET state = ?, error = ?, updated_at = ?, finished_at = ? WHERE id = ?",
                (state, error, now, now, task_id),
            )
            if state in {"failed", "cancelled"}:
                conn.execute(
                    "UPDATE task_steps SET state = 'skipped', updated_at = ? WHERE task_id = ? AND state = 'pending'",
                    (now, task_id),
                )
                conn.execute(
                    "UPDATE task_steps SET state = ?, updated_at = ? WHERE task_id = ? AND state IN ('running','waiting_approval')",
                    (state, now, task_id),
                )
                conn.execute(
                    "UPDATE tool_runs SET state = ?, error = COALESCE(error, ?), finished_at = ? WHERE task_id = ? AND state IN ('running','pending_approval')",
                    (state, error or state, now, task_id),
                )
            conn.commit()
        finally:
            conn.close()
        self._emit(task_id, row["project_id"], event_type, state, payload)

    def _fail(self, task_id: str, message: str, code: str = "agent_error") -> None:
        self._finish_by_id(task_id, "failed", message, "task.failed", {"message": message, "code": code})

    # --- execution -------------------------------------------------------

    async def _run(self, task_id: str) -> None:
        control = self._controls.get(task_id)
        try:
            if control is not None:
                await self._execute(task_id, control)
        except asyncio.CancelledError:
            conn = self.db.connect()
            try:
                row = conn.execute("SELECT state FROM agent_tasks WHERE id = ?", (task_id,)).fetchone()
            finally:
                conn.close()
            if row is not None and row["state"] not in TERMINAL_STATES:
                self._finish_by_id(task_id, "cancelled", None, "task.cancelled", {"message": "Cancelled."})
        except ProviderError as exc:
            self._fail(task_id, exc.message, code=exc.code)
        except Exception as exc:  # noqa: BLE001 - task loop must always end in a terminal state
            self._fail(task_id, f"Unexpected error: {exc}", code="internal_error")
        finally:
            self._controls.pop(task_id, None)

    async def _checkpoint(self, task_id: str, project_id: str, control: TaskControl) -> None:
        if control.cancel_requested:
            raise asyncio.CancelledError()
        if control.pause_requested:
            self._set_task_state(task_id, "paused")
            self._emit(task_id, project_id, "task.paused", "paused", {"message": "Task paused."})
            control.resume_gate.clear()
            await control.resume_gate.wait()
            if control.cancel_requested:
                raise asyncio.CancelledError()
            control.pause_requested = False
            self._set_task_state(task_id, "running")
            self._emit(task_id, project_id, "task.resumed", "running", {"message": "Task resumed."})

    async def _complete(
        self, adapter: ProviderAdapter, request: ChatRequest
    ) -> tuple[str, list[dict[str, Any]], dict[str, Any] | None]:
        attempts = 2
        for attempt in range(attempts):
            try:
                text_parts: list[str] = []
                tool_calls: list[dict[str, Any]] = []
                usage: dict[str, Any] | None = None
                async for event in adapter.chat_stream(request):
                    if event.kind == "text_delta":
                        text_parts.append(event.text)
                    elif event.kind == "tool_call" and event.tool_call:
                        tool_calls.append(event.tool_call)
                    elif event.kind == "usage":
                        usage = event.usage
                return "".join(text_parts), tool_calls, usage
            except ProviderError as exc:
                if exc.retryable and attempt < attempts - 1:
                    await asyncio.sleep(self.retry_delay)
                    continue
                raise
        raise ProviderError("provider_error", "Provider request failed.")

    async def _execute(self, task_id: str, control: TaskControl) -> None:
        conn = self.db.connect()
        try:
            row = self._get_row(conn, task_id)
            project_id = row["project_id"]
            project = projects_svc.get_project(conn, project_id)
            scope_rules = projects_svc.active_scope_rules(conn, project_id)
            notes = projects_svc.list_notes(conn, project_id)
            enabled = enabled_tools_for_project(conn, project_id)
            resolved = self.providers.resolve_role(conn, "main")
            adapter = self.providers.adapter_for_profile(resolved["profile"])
            model = resolved["model"]
            params = dict(resolved["params"] or {})
        finally:
            conn.close()

        native = bool(getattr(adapter, "supports_native_tools", False))
        tool_defs = model_tool_schemas(enabled)
        available = sorted(name for name in enabled if name in {tool["name"] for tool in tool_defs})
        system_prompt = prompts.build_system_prompt(
            project=project,
            scope=scope_rules,
            notes=notes,
            tool_names=available,
            native_tools=native,
        )

        plan_messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=prompts.build_plan_prompt(row["prompt"])),
        ]
        plan_text, _, _ = await self._complete(
            adapter, ChatRequest(model=model, messages=plan_messages, params=params)
        )
        planned = prompts.parse_plan(plan_text)

        conn = self.db.connect()
        try:
            now = utcnow()
            plan_steps: list[dict[str, Any]] = []
            for index, item in enumerate(planned, start=1):
                step_id = new_id("stp")
                conn.execute(
                    "INSERT INTO task_steps (id, task_id, sequence, label, state, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
                    (step_id, task_id, index, item["label"], now, now),
                )
                plan_steps.append({"id": step_id, "sequence": index, "label": item["label"]})
            conn.execute("UPDATE agent_tasks SET state = 'running', updated_at = ? WHERE id = ?", (now, task_id))
            conn.commit()
        finally:
            conn.close()
        self._emit(task_id, project_id, "task.plan_ready", "running", {"steps": plan_steps})

        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=prompts.build_task_message(row["prompt"], plan_steps)),
        ]

        for _ in range(MAX_TURNS):
            queued_messages = self._drain_messages(task_id)
            if queued_messages:
                messages.extend(self._deliver_messages(task_id, project_id, queued_messages))
            await self._checkpoint(task_id, project_id, control)
            request = ChatRequest(
                model=model,
                messages=messages,
                params=params,
                tools=tool_defs if native else None,
            )
            text, tool_calls, _usage = await self._complete(adapter, request)
            await self._checkpoint(task_id, project_id, control)
            if not native:
                parsed_calls, final_text = prompts.parse_tool_reply(text)
                if parsed_calls:
                    tool_calls = parsed_calls
                    text = ""
                elif final_text is not None:
                    text = final_text

            rationale = (text or "").strip()
            if tool_calls and rationale:
                self._typed(
                    "agent.message",
                    f"Agent: {rationale[:160]}",
                    payload={"role": "assistant", "content": rationale[:8000], "delivered": True},
                    task_id=task_id,
                    project_id=project_id,
                    status="info",
                )

            if not tool_calls:
                summary = (text or "").strip()[:8000]
                self._mark_pending_steps_skipped(task_id)
                self._finish_by_id(task_id, "completed", None, "task.completed", {"summary": summary})
                return

            normalized_calls: list[dict[str, Any]] = []
            for index, call in enumerate(tool_calls):
                raw_args = call.get("arguments", {})
                if isinstance(raw_args, dict):
                    args_str = dumps(raw_args)
                else:
                    args_str = str(raw_args or "{}")
                normalized_calls.append(
                    {
                        "id": str(call.get("id") or f"call_{index}"),
                        "name": str(call.get("name") or ""),
                        "arguments": args_str,
                    }
                )
            messages.append(ChatMessage(role="assistant", content=text, tool_calls=normalized_calls))

            for index, call in enumerate(tool_calls):
                await self._checkpoint(task_id, project_id, control)
                normalized = normalized_calls[index]
                result_text = await self._handle_tool_call(
                    task_id, project_id, control, normalized, rationale=rationale
                )
                messages.append(
                    ChatMessage(
                        role="tool",
                        content=result_text,
                        tool_call_id=normalized["id"],
                        name=normalized["name"],
                    )
                )

        self._fail(task_id, "Reached the maximum number of steps.", code="max_turns")

    async def _handle_tool_call(
        self,
        task_id: str,
        project_id: str,
        control: TaskControl,
        call: dict[str, Any],
        rationale: str = "",
    ) -> str:
        name = str(call.get("name") or "")
        raw_args = call.get("arguments")
        if isinstance(raw_args, str):
            try:
                raw_args = json.loads(raw_args or "{}")
            except ValueError:
                raw_args = {}
        args = raw_args if isinstance(raw_args, dict) else {}
        short_rationale = (rationale or "").strip()[:500]

        step = self._claim_step(task_id, name, args)
        step_id = step["id"]
        self._emit(
            task_id,
            project_id,
            "step.started",
            "running",
            {
                "step_id": step_id,
                "sequence": step["sequence"],
                "label": step["label"],
                "tool_name": name,
                "args": args,
            },
        )
        target = str(args.get("url") or args.get("host") or args.get("target") or args.get("title") or "")
        self._typed(
            "tool.queued",
            f"{name} queued" + (f": {target[:160]}" if target else ""),
            payload={
                "step_id": step_id,
                "step_number": step["sequence"],
                "tool": name,
                "tool_name": name,
                "args": args,
                "rationale": short_rationale,
            },
            task_id=task_id,
            project_id=project_id,
            status="queued",
        )
        self._set_task_state(task_id, "running")
        request = ToolRequest(name, args)

        try:
            try:
                result = await self.broker.execute(
                    project_id=project_id,
                    task_id=task_id,
                    step_id=step_id,
                    request=request,
                    rationale=short_rationale,
                )
            except ApprovalRequired as exc:
                rejection_text = await self._await_approval(task_id, project_id, control, exc, step, request, short_rationale)
                if rejection_text is not None:
                    return rejection_text
                try:
                    result = await self.broker.execute(
                        project_id=project_id,
                        task_id=task_id,
                        step_id=step_id,
                        request=request,
                        approval_given=True,
                        reuse_run_id=exc.run_id,
                        rationale=short_rationale,
                    )
                except PolicyDenied as denied:
                    return self._record_denied(task_id, project_id, step_id, name, denied.decision)
        except PolicyDenied as denied:
            return self._record_denied(task_id, project_id, step_id, name, denied.decision)

        text = self._record_result(task_id, project_id, step_id, name, result)
        self._typed(
            "task.progress",
            f"Step {step['sequence']} {name} {'completed' if result.ok else 'failed'}",
            payload={
                "step_id": step_id,
                "step_number": step["sequence"],
                "tool": name,
                "tool_name": name,
                "ok": result.ok,
                "run_id": result.run_id,
                "error": result.error,
            },
            task_id=task_id,
            project_id=project_id,
            status="success" if result.ok else "failed",
            execution_id=result.run_id,
        )
        return text

    async def _await_approval(
        self,
        task_id: str,
        project_id: str,
        control: TaskControl,
        exc: ApprovalRequired,
        step: dict[str, Any],
        request: ToolRequest,
        rationale: str = "",
    ) -> str | None:
        """Wait for the user's approval decision. Returns None when approved, or a message for the model when rejected."""
        step_id = step["id"]
        control.pending_step_id = step_id
        control.pending_run_id = exc.run_id
        control.approval_result = None
        control.approval_event.clear()
        spec = get_spec(request.tool)
        self._set_step_state(step_id, "waiting_approval")
        self._set_task_state(task_id, "waiting_approval")
        self._emit(
            task_id,
            project_id,
            "task.waiting_approval",
            "waiting_approval",
            {
                "step_id": step_id,
                "tool_name": request.tool,
                "args": request.args,
                "reason": exc.decision.reason,
                "run_id": exc.run_id,
                "risk_class": spec.risk_class if spec is not None else "unknown",
                "rationale": rationale,
            },
        )
        await control.approval_event.wait()
        control.pending_step_id = None
        if control.cancel_requested:
            raise asyncio.CancelledError()
        decision = control.approval_result
        control.approval_result = None
        if decision == "approved":
            self._set_task_state(task_id, "running")
            self._set_step_state(step_id, "running")
            self._emit(
                task_id,
                project_id,
                "tool.approved",
                "running",
                {"step_id": step_id, "tool_name": request.tool, "run_id": exc.run_id},
            )
            return

        conn = self.db.connect()
        try:
            conn.execute(
                "UPDATE tool_runs SET state = 'rejected', error = 'Rejected by user', finished_at = ? WHERE id = ? AND state = 'pending_approval'",
                (utcnow(), exc.run_id),
            )
            conn.commit()
            audit.record(
                conn,
                "user",
                "tool.rejected",
                "tool_run",
                exc.run_id,
                decision="deny",
                project_id=project_id,
                metadata={"tool": request.tool, "task_id": task_id},
            )
        finally:
            conn.close()
        self._set_step_state(step_id, "rejected", result={"rejected": True})
        self._set_task_state(task_id, "running")
        self._emit(
            task_id,
            project_id,
            "tool.rejected",
            "denied",
            {"step_id": step_id, "tool_name": request.tool, "run_id": exc.run_id},
        )
        return "The user rejected this tool action. Do not retry the same action. Choose a different approach or finish with a summary."

    def _record_denied(self, task_id: str, project_id: str, step_id: str, tool_name: str, decision) -> str:
        self._set_step_state(step_id, "denied", result={"denied": decision.code, "reason": decision.reason})
        self._set_task_state(task_id, "running")
        self._emit(
            task_id,
            project_id,
            "tool.denied",
            "denied",
            {"step_id": step_id, "tool_name": tool_name, "code": decision.code, "reason": decision.reason},
        )
        self._typed(
            "task.progress",
            f"{tool_name} denied by policy ({decision.code})",
            payload={"step_id": step_id, "tool": tool_name, "tool_name": tool_name, "ok": False, "code": decision.code},
            task_id=task_id,
            project_id=project_id,
            status="denied",
        )
        return f"Denied by policy ({decision.code}): {decision.reason}"

    def _record_result(self, task_id: str, project_id: str, step_id: str, tool_name: str, result) -> str:
        state = "completed" if result.ok else "failed"
        self._set_step_state(
            step_id,
            state,
            result={"ok": result.ok, "error": result.error, "output": result.output},
        )
        self._emit(
            task_id,
            project_id,
            "tool.completed",
            state,
            {
                "step_id": step_id,
                "tool_name": tool_name,
                "ok": result.ok,
                "error": result.error,
                "output": result.output,
            },
        )
        self._emit(task_id, project_id, "step.completed", state, {"step_id": step_id, "tool_name": tool_name, "ok": result.ok})
        payload_text = dumps(result.output if result.ok else {"error": result.error})
        if len(payload_text) > 8000:
            payload_text = payload_text[:8000] + "...(truncated)"
        if result.ok:
            return f"Tool {tool_name} succeeded. Result: {payload_text}"
        return f"Tool {tool_name} failed. Error: {result.error}. Partial output: {payload_text}"

    # --- recovery and shutdown ------------------------------------------

    def recover_interrupted(self) -> int:
        conn = self.db.connect()
        try:
            rows = conn.execute(
                "SELECT id, project_id FROM agent_tasks WHERE state IN ('planning','running','waiting_approval','paused')"
            ).fetchall()
            if not rows:
                return 0
            now = utcnow()
            conn.execute(
                "UPDATE agent_tasks SET state = 'failed', error = 'Interrupted by restart', updated_at = ?, finished_at = ? "
                "WHERE state IN ('planning','running','waiting_approval','paused')",
                (now, now),
            )
            conn.execute(
                "UPDATE task_steps SET state = 'failed', updated_at = ? WHERE state IN ('running','waiting_approval')", (now,)
            )
            conn.execute(
                "UPDATE tool_runs SET state = 'failed', error = COALESCE(error, 'Interrupted by restart'), finished_at = ? "
                "WHERE state IN ('running','pending_approval')",
                (now,),
            )
            conn.commit()
            for row in rows:
                event_id = new_id("evt")
                payload = {"message": "Backend restarted while the task was active. Start a new task to continue."}
                conn.execute(
                    "INSERT INTO activity_events (id, project_id, task_id, event_type, status, payload, created_at) "
                    "VALUES (?, ?, ?, 'task.failed', 'failed', ?, ?)",
                    (event_id, row["project_id"], row["id"], dumps(payload), now),
                )
            conn.commit()
            for row in rows:
                self._typed(
                    "task.failed",
                    "Task failed: interrupted by restart",
                    payload={"message": "Backend restarted while the task was active. Start a new task to continue.", "code": "interrupted"},
                    task_id=row["id"],
                    project_id=row["project_id"],
                    status="failed",
                    source="system",
                )
            return len(rows)
        finally:
            conn.close()

    def shutdown(self) -> None:
        for control in list(self._controls.values()):
            control.cancel_requested = True
            control.resume_gate.set()
            control.approval_event.set()
            if control.loop_task is not None and not control.loop_task.done():
                control.loop_task.cancel()
        self._controls.clear()
