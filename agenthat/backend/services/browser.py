"""Project-bound browser sessions, history, and observation capture."""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import urlsplit

from ..errors import not_found, validation_error
from ..utils import new_id, utcnow
from . import audit, observations as observations_svc, projects as projects_svc


def normalize_browser_url(url: str) -> str:
    value = (url or "").strip()
    if not value:
        return "about:blank"
    if value == "about:blank":
        return value
    if len(value) > 4096:
        raise validation_error("URL is too long.")
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise validation_error("Invalid URL.") from exc
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise validation_error("Only http:// and https:// URLs can be opened in the research browser.")
    if parsed.username or parsed.password:
        raise validation_error("URLs with embedded credentials are not allowed.")
    return value


def _dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "url": row["url"],
        "title": row["title"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_session(conn: sqlite3.Connection, session_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM browser_sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise not_found("Browser session", session_id)
    return _dict(row)


def list_sessions(conn: sqlite3.Connection, project_id: str | None = None) -> list[dict[str, Any]]:
    if project_id:
        rows = conn.execute(
            "SELECT * FROM browser_sessions WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM browser_sessions ORDER BY updated_at DESC").fetchall()
    return [_dict(row) for row in rows]


def _emit(
    execution: Any,
    event_type: str,
    summary: str,
    *,
    project_id: str | None,
    payload: dict[str, Any],
    status: str = "info",
) -> None:
    if execution is None:
        return
    try:
        execution.emit(
            event_type,
            summary,
            payload=payload,
            project_id=project_id,
            status=status,
            source="browser",
        )
    except Exception:  # noqa: BLE001 - live events must never break browser actions
        pass


def create_session(conn: sqlite3.Connection, project_id: str, *, execution: Any = None) -> dict[str, Any]:
    projects_svc.get_project(conn, project_id)
    session_id = new_id("brw")
    now = utcnow()
    conn.execute(
        "INSERT INTO browser_sessions (id, project_id, url, title, status, created_at, updated_at) "
        "VALUES (?, ?, 'about:blank', '', 'open', ?, ?)",
        (session_id, project_id, now, now),
    )
    conn.commit()
    audit.record(conn, "user", "browser.session_opened", "browser_session", session_id, project_id=project_id)
    _emit(
        execution,
        "browser.session_opened",
        "Browser session opened",
        project_id=project_id,
        payload={"session_id": session_id, "url": "about:blank", "title": "", "status": "open"},
        status="success",
    )
    return get_session(conn, session_id)


def update_session(conn: sqlite3.Connection, session_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    existing = get_session(conn, session_id)
    url = existing["url"]
    title = existing["title"]
    if changes.get("url") is not None:
        url = normalize_browser_url(str(changes["url"]))
    if changes.get("title") is not None:
        title = str(changes["title"])[:300]
    conn.execute(
        "UPDATE browser_sessions SET url = ?, title = ?, updated_at = ? WHERE id = ?",
        (url, title, utcnow(), session_id),
    )
    conn.commit()
    return get_session(conn, session_id)


def add_history(
    conn: sqlite3.Connection, session_id: str, url: str, title: str = "", *, execution: Any = None
) -> dict[str, Any]:
    session = get_session(conn, session_id)
    normalized = normalize_browser_url(url)
    hist_id = new_id("bhs")
    now = utcnow()
    conn.execute(
        "INSERT INTO browser_history (id, project_id, session_id, url, title, visited_at) VALUES (?, ?, ?, ?, ?, ?)",
        (hist_id, session["project_id"], session_id, normalized, (title or "")[:300], now),
    )
    conn.execute(
        "UPDATE browser_sessions SET url = ?, title = ?, updated_at = ? WHERE id = ?",
        (normalized, (title or session["title"])[:300], now, session_id),
    )
    conn.commit()
    audit.record(
        conn,
        "user",
        "browser.visited",
        "browser_session",
        session_id,
        project_id=session["project_id"],
        metadata={"url": normalized},
    )
    clean_title = (title or "")[:300]
    _emit(
        execution,
        "browser.navigated",
        f"Browser: {normalized}",
        project_id=session["project_id"],
        payload={
            "session_id": session_id,
            "url": normalized,
            "title": clean_title,
            "status": "loaded" if clean_title else "loading",
            "history_id": hist_id,
        },
        status="success" if clean_title else "running",
    )
    return {"id": hist_id, "session_id": session_id, "url": normalized, "title": clean_title, "visited_at": now}


def history(conn: sqlite3.Connection, session_id: str, limit: int = 100) -> list[dict[str, Any]]:
    get_session(conn, session_id)
    rows = conn.execute(
        "SELECT * FROM browser_history WHERE session_id = ? ORDER BY visited_at DESC, rowid DESC LIMIT ?",
        (session_id, max(1, min(limit, 500))),
    ).fetchall()
    return [
        {
            "id": row["id"],
            "session_id": row["session_id"],
            "url": row["url"],
            "title": row["title"],
            "visited_at": row["visited_at"],
        }
        for row in rows
    ]


def close_session(conn: sqlite3.Connection, session_id: str, *, execution: Any = None) -> dict[str, Any]:
    session = get_session(conn, session_id)
    conn.execute(
        "UPDATE browser_sessions SET status = 'closed', updated_at = ? WHERE id = ?", (utcnow(), session_id)
    )
    conn.commit()
    audit.record(conn, "user", "browser.session_closed", "browser_session", session_id, project_id=session["project_id"])
    _emit(
        execution,
        "browser.closed",
        f"Browser session closed: {session.get('url') or 'about:blank'}",
        project_id=session["project_id"],
        payload={"session_id": session_id, "url": session.get("url") or "about:blank", "title": session.get("title") or ""},
        status="success",
    )
    return get_session(conn, session_id)


def save_observation(
    conn: sqlite3.Connection,
    session_id: str,
    *,
    title: str | None = None,
    summary: str = "",
    target: str | None = None,
    data: dict[str, Any] | None = None,
    execution: Any = None,
) -> dict[str, Any]:
    session = get_session(conn, session_id)
    page_title = (title or session["title"] or session["url"] or "Browser observation").strip()
    obs_data = {"session_id": session_id, "url": session["url"]}
    if data:
        obs_data.update(data)
    return observations_svc.create_observation(
        conn,
        session["project_id"],
        title=page_title[:300],
        summary=summary,
        target=target if target is not None else (session["url"] if session["url"] != "about:blank" else ""),
        data=obs_data,
        source="browser",
        actor="user",
        execution=execution,
    )
