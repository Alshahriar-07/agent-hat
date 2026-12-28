"""Persisted typed execution events with global order and SSE replay."""

from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from typing import Any, AsyncIterator

from ..db import Database
from ..utils import dumps, loads, new_id, utcnow
from .events import EventBus

GLOBAL = "global"
DEFAULT_LIMIT = 500
MAX_LIMIT = 5000
MAX_SUMMARY = 1000
MAX_STRING = 8000
MAX_PAYLOAD_BYTES = 16_000

SENSITIVE_FRAGMENTS = (
    "api_key",
    "apikey",
    "authorization",
    "password",
    "passwd",
    "secret",
    "cookie",
    "credential",
    "access_token",
    "refresh_token",
    "id_token",
)
SENSITIVE_EXACT = {"token", "auth", "key", "session_token"}
BEARER_RE = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+")
SK_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}")
KEY_VALUE_RE = re.compile(r"(?i)\b(api[_-]?key|token|password|secret)\s*[:=]\s*[^\s,;]+")


def _key_is_sensitive(key: Any) -> bool:
    name = str(key).strip().lower().replace("-", "_")
    if name in SENSITIVE_EXACT:
        return True
    return any(fragment in name for fragment in SENSITIVE_FRAGMENTS)


def _clean_text(value: str, limit: int = MAX_STRING) -> str:
    text = BEARER_RE.sub("Bearer [redacted]", value)
    text = SK_RE.sub("sk-[redacted]", text)
    text = KEY_VALUE_RE.sub(lambda match: f"{match.group(1)}=[redacted]", text)
    if len(text) > limit:
        text = text[:limit] + "...(truncated)"
    return text


def sanitize(value: Any, depth: int = 0) -> Any:
    """Remove secret-looking values and bound the size of nested payloads."""
    if depth > 6:
        return "[truncated]"
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in list(value.items())[:200]:
            if _key_is_sensitive(key):
                result[str(key)] = "[redacted]"
            else:
                result[str(key)] = sanitize(item, depth + 1)
        return result
    if isinstance(value, (list, tuple, set)):
        return [sanitize(item, depth + 1) for item in list(value)[:200]]
    if isinstance(value, str):
        return _clean_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _clean_text(str(value), 500)


def _bounded_payload(payload: dict[str, Any] | None) -> tuple[dict[str, Any], str]:
    clean = sanitize(payload or {})
    if not isinstance(clean, dict):
        clean = {"value": clean}
    text = dumps(clean)
    if len(text.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        clean = {"truncated": True, "preview": text[: MAX_PAYLOAD_BYTES // 2]}
        text = dumps(clean)
    return clean, text


def event_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    created = row["created_at"]
    return {
        "seq": row["seq"],
        "id": row["id"],
        "project_id": row["project_id"],
        "task_id": row["task_id"],
        "execution_id": row["execution_id"],
        "event_type": row["event_type"],
        "status": row["status"],
        "summary": row["summary"],
        "payload": loads(row["payload"], {}),
        "source": row["source"],
        "timestamp": created,
        "created_at": created,
    }


class ExecutionEventService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.bus = EventBus()

    # --- write ------------------------------------------------------------

    def emit(
        self,
        event_type: str,
        summary: str = "",
        *,
        payload: dict[str, Any] | None = None,
        task_id: str | None = None,
        project_id: str | None = None,
        status: str = "info",
        execution_id: str | None = None,
        source: str = "agent",
    ) -> dict[str, Any]:
        clean, payload_text = _bounded_payload(payload)
        event_id = new_id("evt")
        created = utcnow()
        clean_summary = _clean_text(summary or "", MAX_SUMMARY)
        conn = self.db.connect()
        try:
            cursor = conn.execute(
                "INSERT INTO execution_events (id, project_id, task_id, execution_id, event_type, status, summary, payload, source, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event_id,
                    project_id,
                    task_id,
                    execution_id,
                    event_type,
                    status,
                    clean_summary,
                    payload_text,
                    source,
                    created,
                ),
            )
            seq = int(cursor.lastrowid)
            conn.commit()
        finally:
            conn.close()
        event = {
            "seq": seq,
            "id": event_id,
            "project_id": project_id,
            "task_id": task_id,
            "execution_id": execution_id,
            "event_type": event_type,
            "status": status,
            "summary": clean_summary,
            "payload": clean,
            "source": source,
            "timestamp": created,
            "created_at": created,
        }
        self.bus.publish(GLOBAL, event)
        return event

    # --- read -------------------------------------------------------------

    def _fetch_after(
        self,
        after_seq: int,
        project_id: str | None,
        task_id: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        clauses = ["seq > ?"]
        params: list[Any] = [after_seq]
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if task_id:
            clauses.append("task_id = ?")
            params.append(task_id)
        sql = (
            f"SELECT * FROM execution_events WHERE {' AND '.join(clauses)} ORDER BY seq ASC LIMIT ?"
        )
        params.append(max(1, min(limit, MAX_LIMIT)))
        conn = self.db.connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
        return [event_dict(row) for row in rows]

    def list(
        self,
        after_seq: int = 0,
        *,
        project_id: str | None = None,
        task_id: str | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> list[dict[str, Any]]:
        return self._fetch_after(max(0, int(after_seq or 0)), project_id, task_id, limit)

    def latest_seq(self) -> int:
        conn = self.db.connect()
        try:
            row = conn.execute("SELECT COALESCE(MAX(seq), 0) AS m FROM execution_events").fetchone()
            return int(row["m"])
        finally:
            conn.close()

    def _matches(self, event: dict[str, Any], project_id: str | None, task_id: str | None) -> bool:
        if project_id and event.get("project_id") != project_id:
            return False
        if task_id and event.get("task_id") != task_id:
            return False
        return True

    @staticmethod
    def _sse(event: dict[str, Any]) -> str:
        data = json.dumps(event, ensure_ascii=False)
        return f"id: {event['seq']}\nevent: execution\ndata: {data}\n\n"

    async def stream(
        self,
        request: Any,
        after_seq: int = 0,
        project_id: str | None = None,
        task_id: str | None = None,
    ) -> AsyncIterator[str]:
        last = max(0, int(after_seq or 0))
        queue = self.bus.subscribe(GLOBAL)
        try:
            # Replay persisted events first, in batches, then follow live.
            while True:
                rows = self._fetch_after(last, project_id, task_id, DEFAULT_LIMIT)
                for event in rows:
                    if event["seq"] <= last:
                        continue
                    last = event["seq"]
                    yield self._sse(event)
                    if await request.is_disconnected():
                        return
                if len(rows) < DEFAULT_LIMIT:
                    break
            while True:
                if await request.is_disconnected():
                    return
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    # Catch up on anything the in-memory queue dropped, then ping.
                    missed = self._fetch_after(last, project_id, task_id, DEFAULT_LIMIT)
                    for item in missed:
                        last = item["seq"]
                        yield self._sse(item)
                    if not missed:
                        yield ": ping\n\n"
                    continue
                if event["seq"] <= last or not self._matches(event, project_id, task_id):
                    continue
                last = event["seq"]
                yield self._sse(event)
        finally:
            self.bus.unsubscribe(GLOBAL, queue)
