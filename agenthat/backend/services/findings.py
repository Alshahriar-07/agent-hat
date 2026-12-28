"""Findings lifecycle service."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..errors import ApiError, not_found, validation_error
from ..utils import dumps, loads, new_id, utcnow
from . import audit, projects as projects_svc

SEVERITIES = ["info", "low", "medium", "high", "critical"]
CONFIDENCES = ["low", "medium", "high"]
STATUSES = [
    "draft",
    "needs_review",
    "confirmed",
    "report_ready",
    "submitted",
    "resolved",
    "duplicate",
    "not_applicable",
]
STATUS_LABELS = {
    "draft": "Draft",
    "needs_review": "Needs Review",
    "confirmed": "Confirmed by User",
    "report_ready": "Report Ready",
    "submitted": "Submitted",
    "resolved": "Resolved",
    "duplicate": "Duplicate",
    "not_applicable": "Not Applicable",
}
USER_ONLY_STATUSES = {"confirmed", "report_ready", "submitted", "resolved", "duplicate", "not_applicable"}
EDITABLE_FIELDS = [
    "title",
    "category",
    "severity",
    "confidence",
    "status",
    "asset",
    "description",
    "impact",
    "remediation",
    "refs",
    "observation_ids",
]


def _dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "task_id": row["task_id"],
        "title": row["title"],
        "category": row["category"],
        "severity": row["severity"],
        "confidence": row["confidence"],
        "status": row["status"],
        "status_label": STATUS_LABELS.get(row["status"], row["status"]),
        "asset": row["asset"],
        "description": row["description"],
        "impact": row["impact"],
        "remediation": row["remediation"],
        "refs": loads(row["refs"], []),
        "observation_ids": loads(row["observation_ids"], []),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _validate_enums(data: dict[str, Any]) -> None:
    if "severity" in data and data["severity"] not in SEVERITIES:
        raise validation_error(f"Invalid severity. Use one of: {', '.join(SEVERITIES)}")
    if "confidence" in data and data["confidence"] not in CONFIDENCES:
        raise validation_error(f"Invalid confidence. Use one of: {', '.join(CONFIDENCES)}")
    if "status" in data and data["status"] not in STATUSES:
        raise validation_error(f"Invalid status. Use one of: {', '.join(STATUSES)}")


def get_finding(conn: sqlite3.Connection, finding_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone()
    if row is None:
        raise not_found("Finding", finding_id)
    return _dict(row)


def list_findings(
    conn: sqlite3.Connection,
    project_id: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    if severity:
        clauses.append("severity = ?")
        params.append(severity)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM findings {where} ORDER BY updated_at DESC, rowid DESC LIMIT ?",
        (*params, max(1, min(limit, 1000))),
    ).fetchall()
    return [_dict(row) for row in rows]


def create_finding(
    conn: sqlite3.Connection,
    project_id: str,
    data: dict[str, Any],
    *,
    actor: str = "user",
    task_id: str | None = None,
    execution: Any = None,
) -> dict[str, Any]:
    projects_svc.get_project(conn, project_id)
    title = str(data.get("title") or "").strip()
    if not title:
        raise validation_error("Finding title is required.")
    if len(title) > 300:
        raise validation_error("Finding title is too long.")
    status = str(data.get("status") or "draft")
    if actor != "user" and status in USER_ONLY_STATUSES:
        raise ApiError(403, "user_action_required", "Only the user can confirm or finalize a finding.")
    _validate_enums(data)
    now = utcnow()
    finding_id = new_id("fnd")
    conn.execute(
        "INSERT INTO findings (id, project_id, task_id, title, category, severity, confidence, status, asset, description, impact, remediation, refs, observation_ids, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            finding_id,
            project_id,
            task_id,
            title,
            str(data.get("category") or ""),
            str(data.get("severity") or "info"),
            str(data.get("confidence") or "low"),
            status,
            str(data.get("asset") or ""),
            str(data.get("description") or ""),
            str(data.get("impact") or ""),
            str(data.get("remediation") or ""),
            dumps(data.get("refs") if isinstance(data.get("refs"), list) else []),
            dumps(data.get("observation_ids") if isinstance(data.get("observation_ids"), list) else []),
            now,
            now,
        ),
    )
    conn.commit()
    audit.record(
        conn,
        actor,
        "finding.created",
        "finding",
        finding_id,
        project_id=project_id,
        metadata={"severity": data.get("severity", "info"), "status": status},
    )
    if execution is not None:
        try:
            execution.emit(
                "finding.created",
                f"Finding {'draft ' if status == 'draft' else ''}created: {title}",
                payload={
                    "finding_id": finding_id,
                    "title": title,
                    "severity": str(data.get("severity") or "info"),
                    "confidence": str(data.get("confidence") or "low"),
                    "status": status,
                    "asset": str(data.get("asset") or ""),
                    "actor": actor,
                },
                project_id=project_id,
                task_id=task_id,
                status="success",
                source="agent" if actor == "agent" else "user",
            )
        except Exception:  # noqa: BLE001
            pass
    return get_finding(conn, finding_id)


def update_finding(
    conn: sqlite3.Connection,
    finding_id: str,
    changes: dict[str, Any],
    *,
    actor: str = "user",
    execution: Any = None,
) -> dict[str, Any]:
    existing = get_finding(conn, finding_id)
    if "status" in changes:
        new_status = changes["status"]
        if new_status in USER_ONLY_STATUSES and actor != "user":
            raise ApiError(
                403,
                "user_action_required",
                "Only the user can confirm or finalize a finding.",
            )
    _validate_enums(changes)
    fields: list[str] = []
    values: list[Any] = []
    for key in EDITABLE_FIELDS:
        if key not in changes or changes[key] is None:
            continue
        value = changes[key]
        if key == "title":
            value = str(value).strip()
            if not value:
                raise validation_error("Finding title cannot be empty.")
            if len(value) > 300:
                raise validation_error("Finding title is too long.")
        elif key in {"refs", "observation_ids"}:
            if not isinstance(value, list):
                raise validation_error(f"{key} must be a list.")
            value = dumps([str(item) for item in value])
        else:
            value = str(value)
        fields.append(f"{key} = ?")
        values.append(value)
    if fields:
        fields.append("updated_at = ?")
        values.append(utcnow())
        values.append(finding_id)
        conn.execute(f"UPDATE findings SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()
        action = "finding.status_changed" if "status" in changes and changes["status"] != existing["status"] else "finding.updated"
        metadata = {"fields": [k for k in changes if k in EDITABLE_FIELDS]}
        if action == "finding.status_changed":
            metadata["from"] = existing["status"]
            metadata["to"] = changes["status"]
        audit.record(conn, actor, action, "finding", finding_id, project_id=existing["project_id"], metadata=metadata)
        updated = get_finding(conn, finding_id)
        if execution is not None:
            try:
                execution.emit(
                    "finding.updated",
                    f"Finding updated: {updated['title']} ({updated['status']})",
                    payload={
                        "finding_id": finding_id,
                        "title": updated["title"],
                        "severity": updated["severity"],
                        "status": updated["status"],
                        "previous_status": existing["status"],
                        "fields": metadata.get("fields", []),
                        "actor": actor,
                    },
                    project_id=existing["project_id"],
                    task_id=updated.get("task_id"),
                    status="success",
                    source="agent" if actor == "agent" else "user",
                )
            except Exception:  # noqa: BLE001
                pass
        return updated
    return get_finding(conn, finding_id)


def delete_finding(conn: sqlite3.Connection, finding_id: str) -> None:
    existing = get_finding(conn, finding_id)
    conn.execute("DELETE FROM findings WHERE id = ?", (finding_id,))
    conn.commit()
    audit.record(conn, "user", "finding.deleted", "finding", finding_id, project_id=existing["project_id"])
