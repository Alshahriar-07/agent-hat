"""Audit trail service."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..utils import dumps, loads, new_id, utcnow


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "actor": row["actor"],
        "action": row["action"],
        "resource_type": row["resource_type"],
        "resource_id": row["resource_id"],
        "decision": row["decision"],
        "metadata": loads(row["metadata"], {}),
        "project_id": row["project_id"],
        "created_at": row["created_at"],
    }


def record(
    conn: sqlite3.Connection,
    actor: str,
    action: str,
    resource_type: str = "",
    resource_id: str = "",
    decision: str = "allow",
    metadata: dict[str, Any] | None = None,
    project_id: str | None = None,
) -> dict:
    event = {
        "id": new_id("aud"),
        "actor": actor,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "decision": decision,
        "metadata": metadata or {},
        "project_id": project_id,
        "created_at": utcnow(),
    }
    conn.execute(
        "INSERT INTO audit_events (id, actor, action, resource_type, resource_id, decision, metadata, project_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            event["id"],
            event["actor"],
            event["action"],
            event["resource_type"],
            event["resource_id"],
            event["decision"],
            dumps(event["metadata"]),
            event["project_id"],
            event["created_at"],
        ),
    )
    conn.commit()
    return event


def list_events(
    conn: sqlite3.Connection,
    project_id: str | None = None,
    limit: int = 200,
    actor: str | None = None,
    decision: str | None = None,
) -> list[dict]:
    limit = max(1, min(int(limit), 1000))
    clauses: list[str] = []
    params: list[Any] = []
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    if actor:
        clauses.append("actor = ?")
        params.append(actor)
    if decision:
        clauses.append("decision = ?")
        params.append(decision)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM audit_events {where} ORDER BY created_at DESC, rowid DESC LIMIT ?",
        (*params, limit),
    ).fetchall()
    return [_row_to_dict(row) for row in rows]
