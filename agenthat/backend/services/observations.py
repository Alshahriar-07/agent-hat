"""Observation (recon) storage service."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..errors import not_found, validation_error
from ..security.scope import evaluate
from ..utils import dumps, loads, new_id, utcnow
from . import audit, projects as projects_svc


def _dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "task_id": row["task_id"],
        "source": row["source"],
        "title": row["title"],
        "summary": row["summary"],
        "data": loads(row["data"], {}),
        "target": row["target"],
        "scope_status": row["scope_status"],
        "observed_at": row["observed_at"],
        "created_at": row["created_at"],
    }


def scope_label_for_target(conn: sqlite3.Connection, project_id: str, target: str) -> str:
    if not target.strip():
        return "not_applicable"
    rules = projects_svc.active_scope_rules(conn, project_id)
    decision = evaluate(rules, target)
    if decision.allowed:
        return "in_scope"
    if decision.decision == "needs_review":
        return "needs_review"
    return "out_of_scope"


def create_observation(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    title: str,
    summary: str = "",
    target: str = "",
    data: dict[str, Any] | None = None,
    source: str = "manual",
    task_id: str | None = None,
    actor: str = "user",
    execution: Any = None,
) -> dict[str, Any]:
    projects_svc.get_project(conn, project_id)
    title = (title or "").strip()
    if not title:
        raise validation_error("Observation title is required.")
    if len(title) > 300:
        raise validation_error("Observation title is too long.")
    observed_at = utcnow()
    obs_id = new_id("obs")
    scope_status = scope_label_for_target(conn, project_id, target or "")
    conn.execute(
        "INSERT INTO observations (id, project_id, task_id, source, title, summary, data, target, scope_status, observed_at, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            obs_id,
            project_id,
            task_id,
            source or "manual",
            title,
            summary or "",
            dumps(data or {}),
            (target or "").strip(),
            scope_status,
            observed_at,
            observed_at,
        ),
    )
    conn.commit()
    audit.record(
        conn,
        actor,
        "observation.created",
        "observation",
        obs_id,
        project_id=project_id,
        metadata={"source": source, "scope_status": scope_status},
    )
    if execution is not None:
        try:
            execution.emit(
                "observation.created",
                f"Observation saved: {title}",
                payload={
                    "observation_id": obs_id,
                    "title": title,
                    "target": (target or "").strip(),
                    "scope_status": scope_status,
                    "source": source or "manual",
                },
                project_id=project_id,
                task_id=task_id,
                status="success",
                source=source if source in {"agent", "browser"} else "user",
            )
        except Exception:  # noqa: BLE001
            pass
    return get_observation(conn, obs_id)


def get_observation(conn: sqlite3.Connection, obs_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM observations WHERE id = ?", (obs_id,)).fetchone()
    if row is None:
        raise not_found("Observation", obs_id)
    return _dict(row)


def list_observations(
    conn: sqlite3.Connection,
    project_id: str | None = None,
    source: str | None = None,
    scope_status: str | None = None,
    limit: int = 300,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    if source:
        clauses.append("source = ?")
        params.append(source)
    if scope_status:
        clauses.append("scope_status = ?")
        params.append(scope_status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM observations {where} ORDER BY observed_at DESC, rowid DESC LIMIT ?",
        (*params, max(1, min(limit, 1000))),
    ).fetchall()
    return [_dict(row) for row in rows]


def update_observation(conn: sqlite3.Connection, obs_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    existing = get_observation(conn, obs_id)
    title = changes.get("title")
    summary = changes.get("summary")
    data = changes.get("data")
    if title is not None and not str(title).strip():
        raise validation_error("Observation title cannot be empty.")
    conn.execute(
        "UPDATE observations SET title = ?, summary = ?, data = ? WHERE id = ?",
        (
            str(title).strip() if title is not None else existing["title"],
            summary if summary is not None else existing["summary"],
            dumps(data) if isinstance(data, dict) else dumps(existing["data"]),
            obs_id,
        ),
    )
    conn.commit()
    audit.record(conn, "user", "observation.updated", "observation", obs_id, project_id=existing["project_id"])
    return get_observation(conn, obs_id)


def delete_observation(conn: sqlite3.Connection, obs_id: str) -> None:
    existing = get_observation(conn, obs_id)
    conn.execute("DELETE FROM observations WHERE id = ?", (obs_id,))
    conn.commit()
    audit.record(conn, "user", "observation.deleted", "observation", obs_id, project_id=existing["project_id"])


def import_observations(
    conn: sqlite3.Connection, project_id: str, items: list[dict[str, Any]], *, execution: Any = None
) -> list[dict[str, Any]]:
    projects_svc.get_project(conn, project_id)
    if len(items) > 500:
        raise validation_error("At most 500 observations can be imported at once.")
    created = []
    for item in items:
        if not isinstance(item, dict) or not str(item.get("title") or "").strip():
            raise validation_error("Every imported observation needs a title.")
        created.append(
            create_observation(
                conn,
                project_id,
                title=str(item["title"]),
                summary=str(item.get("summary") or ""),
                target=str(item.get("target") or ""),
                data=item.get("data") if isinstance(item.get("data"), dict) else {},
                source=str(item.get("source") or "import"),
                execution=execution,
            )
        )
    return created
