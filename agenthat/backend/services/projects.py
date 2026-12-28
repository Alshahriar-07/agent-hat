"""Project, note, and scope-version service."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path
from typing import Any

from ..errors import not_found, validation_error
from ..security.paths import safe_join
from ..security.scope import ScopeRules, validate_rules
from ..utils import dumps, loads, new_id, utcnow
from . import audit


def _project_row(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise not_found("Project", project_id)
    return row


def _latest_scope(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM scope_versions WHERE project_id = ? ORDER BY version DESC LIMIT 1",
        (project_id,),
    ).fetchone()


def active_scope_rules(conn: sqlite3.Connection, project_id: str) -> ScopeRules:
    row = _latest_scope(conn, project_id)
    if row is None:
        return ScopeRules(confirmed=False)
    return ScopeRules.from_version(row)


def _scope_dict(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "version": row["version"],
        "allow_rules": loads(row["allow_rules"], []),
        "deny_rules": loads(row["deny_rules"], []),
        "constraints": loads(row["constraints"], {}),
        "confirmed": bool(row["confirmed_at"]),
        "confirmed_at": row["confirmed_at"],
        "created_at": row["created_at"],
    }


def _counts(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for name, table in (
        ("findings", "findings"),
        ("evidence", "evidence"),
        ("observations", "observations"),
        ("tasks", "agent_tasks"),
        ("notes", "notes"),
    ):
        row = conn.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE project_id = ?", (project_id,)).fetchone()
        counts[name] = int(row["n"])
    return counts


def project_dict(conn: sqlite3.Connection, row: sqlite3.Row, with_counts: bool = True) -> dict:
    data = {
        "id": row["id"],
        "name": row["name"],
        "program": row["program"],
        "description": row["description"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "scope": _scope_dict(_latest_scope(conn, row["id"])),
    }
    if with_counts:
        data["counts"] = _counts(conn, row["id"])
    return data


def list_projects(conn: sqlite3.Connection, include_archived: bool = True) -> list[dict]:
    rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    result = []
    for row in rows:
        if not include_archived and row["status"] == "archived":
            continue
        result.append(project_dict(conn, row))
    return result


def get_project(conn: sqlite3.Connection, project_id: str) -> dict:
    return project_dict(conn, _project_row(conn, project_id))


def create_project(conn: sqlite3.Connection, name: str, program: str = "", description: str = "") -> dict:
    now = utcnow()
    project_id = new_id("prj")
    conn.execute(
        "INSERT INTO projects (id, name, program, description, status, created_at, updated_at) VALUES (?, ?, ?, ?, 'active', ?, ?)",
        (project_id, name, program, description, now, now),
    )
    conn.commit()
    audit.record(conn, "user", "project.created", "project", project_id, project_id=project_id, metadata={"name": name})
    return get_project(conn, project_id)


def update_project(conn: sqlite3.Connection, project_id: str, changes: dict[str, Any]) -> dict:
    _project_row(conn, project_id)
    allowed = {"name", "program", "description", "status"}
    sets: list[str] = []
    params: list[Any] = []
    for key, value in changes.items():
        if key in allowed and value is not None:
            sets.append(f"{key} = ?")
            params.append(value)
    if sets:
        sets.append("updated_at = ?")
        params.append(utcnow())
        params.append(project_id)
        conn.execute(f"UPDATE projects SET {', '.join(sets)} WHERE id = ?", params)
        conn.commit()
        audit.record(conn, "user", "project.updated", "project", project_id, project_id=project_id, metadata={"fields": sorted(k for k in changes if k in allowed)})
    return get_project(conn, project_id)


def set_archived(conn: sqlite3.Connection, project_id: str, archived: bool) -> dict:
    _project_row(conn, project_id)
    status = "archived" if archived else "active"
    conn.execute("UPDATE projects SET status = ?, updated_at = ? WHERE id = ?", (status, utcnow(), project_id))
    conn.commit()
    audit.record(conn, "user", "project.archived" if archived else "project.restored", "project", project_id, project_id=project_id)
    return get_project(conn, project_id)


def delete_project(conn: sqlite3.Connection, project_id: str, projects_dir: Path) -> None:
    _project_row(conn, project_id)
    conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.commit()
    audit.record(conn, "user", "project.deleted", "project", project_id, project_id=None, metadata={"id": project_id})
    try:
        folder = safe_join(projects_dir, project_id)
        if folder.exists():
            shutil.rmtree(folder)
    except (ValueError, OSError):
        pass


# --- Notes -----------------------------------------------------------------


def _note_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "title": row["title"],
        "content": row["content"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_notes(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    _project_row(conn, project_id)
    rows = conn.execute("SELECT * FROM notes WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)).fetchall()
    return [_note_dict(row) for row in rows]


def create_note(conn: sqlite3.Connection, project_id: str, title: str, content: str = "") -> dict:
    _project_row(conn, project_id)
    now = utcnow()
    note_id = new_id("note")
    conn.execute(
        "INSERT INTO notes (id, project_id, title, content, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (note_id, project_id, title, content, now, now),
    )
    conn.commit()
    audit.record(conn, "user", "note.created", "note", note_id, project_id=project_id)
    return _note_dict(conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone())


def get_note(conn: sqlite3.Connection, note_id: str) -> dict:
    row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if row is None:
        raise not_found("Note", note_id)
    return _note_dict(row)


def update_note(conn: sqlite3.Connection, note_id: str, changes: dict[str, Any]) -> dict:
    existing = get_note(conn, note_id)
    title = changes.get("title")
    content = changes.get("content")
    conn.execute(
        "UPDATE notes SET title = ?, content = ?, updated_at = ? WHERE id = ?",
        (
            title if title is not None else existing["title"],
            content if content is not None else existing["content"],
            utcnow(),
            note_id,
        ),
    )
    conn.commit()
    audit.record(conn, "user", "note.updated", "note", note_id, project_id=existing["project_id"])
    return get_note(conn, note_id)


def delete_note(conn: sqlite3.Connection, note_id: str) -> None:
    existing = get_note(conn, note_id)
    conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    conn.commit()
    audit.record(conn, "user", "note.deleted", "note", note_id, project_id=existing["project_id"])


# --- Scope -----------------------------------------------------------------


def list_scope_versions(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    _project_row(conn, project_id)
    rows = conn.execute(
        "SELECT * FROM scope_versions WHERE project_id = ? ORDER BY version DESC", (project_id,)
    ).fetchall()
    return [_scope_dict(row) for row in rows]


def create_scope_version(conn: sqlite3.Connection, project_id: str, allow, deny, constraints) -> dict:
    _project_row(conn, project_id)
    problems = validate_rules(list(allow), list(deny))
    if problems:
        raise validation_error("Scope rules contain invalid entries.", problems)
    if not isinstance(constraints, dict):
        raise validation_error("constraints must be an object.")
    row = conn.execute(
        "SELECT COALESCE(MAX(version), 0) AS v FROM scope_versions WHERE project_id = ?", (project_id,)
    ).fetchone()
    version = int(row["v"]) + 1
    scope_id = new_id("scope")
    conn.execute(
        "INSERT INTO scope_versions (id, project_id, version, allow_rules, deny_rules, constraints, confirmed_at, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, NULL, ?)",
        (scope_id, project_id, version, dumps(list(allow)), dumps(list(deny)), dumps(constraints), utcnow()),
    )
    conn.commit()
    audit.record(
        conn,
        "user",
        "scope.created",
        "scope_version",
        scope_id,
        project_id=project_id,
        metadata={"version": version, "allow_count": len(allow), "deny_count": len(deny)},
    )
    return _scope_dict(conn.execute("SELECT * FROM scope_versions WHERE id = ?", (scope_id,)).fetchone())


def confirm_scope_version(conn: sqlite3.Connection, project_id: str, version_id: str) -> dict:
    _project_row(conn, project_id)
    row = conn.execute(
        "SELECT * FROM scope_versions WHERE id = ? AND project_id = ?", (version_id, project_id)
    ).fetchone()
    if row is None:
        raise not_found("Scope version", version_id)
    now = utcnow()
    conn.execute("UPDATE scope_versions SET confirmed_at = ? WHERE id = ?", (now, version_id))
    conn.commit()
    audit.record(
        conn,
        "user",
        "scope.confirmed",
        "scope_version",
        version_id,
        decision="allow",
        project_id=project_id,
        metadata={"version": row["version"]},
    )
    return _scope_dict(conn.execute("SELECT * FROM scope_versions WHERE id = ?", (version_id,)).fetchone())
