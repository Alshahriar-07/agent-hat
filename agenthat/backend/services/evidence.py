"""Evidence storage, hashing, verification, previews, and derived copies."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import sqlite3
from pathlib import Path
from typing import Any

from ..config import Settings
from ..errors import ApiError, not_found, validation_error
from ..security.paths import safe_filename, safe_join
from ..utils import new_id, utcnow
from . import audit, projects as projects_svc

MAX_EVIDENCE_BYTES = 50 * 1024 * 1024
TEXT_SUFFIXES = {".txt", ".md", ".json", ".html", ".htm", ".xml", ".log", ".csv", ".yaml", ".yml", ".js", ".css", ".ini", ".conf"}


def _dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "finding_id": row["finding_id"],
        "filename": row["filename"],
        "rel_path": row["rel_path"],
        "sha256": row["sha256"],
        "size": row["size"],
        "mime": row["mime"],
        "source": row["source"],
        "kind": row["kind"],
        "derived_from": row["derived_from"],
        "notes": row["notes"],
        "created_at": row["created_at"],
    }


def _file_path(settings: Settings, project_id: str, rel_path: str) -> Path:
    parts = [part for part in rel_path.replace("\\", "/").split("/") if part]
    return safe_join(settings.projects_dir, project_id, *parts)


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def get_evidence(conn: sqlite3.Connection, evidence_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
    if row is None:
        raise not_found("Evidence", evidence_id)
    return _dict(row)


def list_evidence(
    conn: sqlite3.Connection,
    project_id: str | None = None,
    finding_id: str | None = None,
    kind: str | None = None,
    limit: int = 300,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    if finding_id:
        clauses.append("finding_id = ?")
        params.append(finding_id)
    if kind:
        clauses.append("kind = ?")
        params.append(kind)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM evidence {where} ORDER BY created_at DESC, rowid DESC LIMIT ?",
        (*params, max(1, min(limit, 1000))),
    ).fetchall()
    return [_dict(row) for row in rows]


def ingest(
    conn: sqlite3.Connection,
    settings: Settings,
    project_id: str,
    *,
    filename: str,
    content: bytes,
    mime: str | None = None,
    source: str = "manual",
    finding_id: str | None = None,
    kind: str = "original",
    derived_from: str | None = None,
    notes: str = "",
    actor: str = "user",
    execution: Any = None,
) -> dict[str, Any]:
    projects_svc.get_project(conn, project_id)
    if finding_id:
        finding = conn.execute(
            "SELECT id FROM findings WHERE id = ? AND project_id = ?", (finding_id, project_id)
        ).fetchone()
        if finding is None:
            raise not_found("Finding", finding_id)
    if len(content) == 0:
        raise validation_error("Evidence file is empty.")
    if len(content) > MAX_EVIDENCE_BYTES:
        raise ApiError(413, "evidence_too_large", "Evidence file exceeds the 50 MB limit.")
    clean_name = safe_filename(filename or "evidence.bin")
    evidence_id = new_id("evd")
    subdir = "originals" if kind == "original" else "derived"
    rel_path = f"evidence/{subdir}/{evidence_id}__{clean_name}"
    target = _file_path(settings, project_id, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = sha256_bytes(content)
    try:
        target.write_bytes(content)
    except OSError as exc:
        raise ApiError(500, "evidence_write_failed", f"Could not store the evidence file: {exc}") from exc
    guessed = mime or mimetypes.guess_type(clean_name)[0] or "application/octet-stream"
    now = utcnow()
    conn.execute(
        "INSERT INTO evidence (id, project_id, finding_id, filename, rel_path, sha256, size, mime, source, kind, derived_from, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            evidence_id,
            project_id,
            finding_id,
            clean_name,
            rel_path,
            digest,
            len(content),
            guessed,
            source,
            kind,
            derived_from,
            notes,
            now,
        ),
    )
    conn.commit()
    audit.record(
        conn,
        actor,
        "evidence.derived_created" if kind == "derived" else "evidence.added",
        "evidence",
        evidence_id,
        project_id=project_id,
        metadata={"sha256": digest, "size": len(content), "filename": clean_name, "derived_from": derived_from},
    )
    if execution is not None:
        try:
            execution.emit(
                "file.created",
                f"File {'derived' if kind == 'derived' else 'added'} to evidence: {clean_name}",
                payload={
                    "path": rel_path,
                    "filename": clean_name,
                    "size": len(content),
                    "kind": kind,
                    "sha256": digest,
                    "evidence_id": evidence_id,
                    "finding_id": finding_id,
                    "source": "evidence",
                },
                project_id=project_id,
                status="success",
                source="evidence",
            )
        except Exception:  # noqa: BLE001
            pass
    return get_evidence(conn, evidence_id)


def verify(conn: sqlite3.Connection, settings: Settings, evidence_id: str) -> dict[str, Any]:
    row = get_evidence(conn, evidence_id)
    try:
        path = _file_path(settings, row["project_id"], row["rel_path"])
    except ValueError:
        path = None
    result: dict[str, Any]
    if path is None or not path.exists() or not path.is_file():
        result = {
            "evidence_id": evidence_id,
            "ok": False,
            "status": "missing",
            "expected_sha256": row["sha256"],
            "actual_sha256": None,
        }
    else:
        actual = sha256_file(path)
        ok = actual == row["sha256"]
        result = {
            "evidence_id": evidence_id,
            "ok": ok,
            "status": "verified" if ok else "modified",
            "expected_sha256": row["sha256"],
            "actual_sha256": actual,
        }
    audit.record(
        conn,
        "user",
        "evidence.verified",
        "evidence",
        evidence_id,
        decision="allow" if result["ok"] else "deny",
        project_id=row["project_id"],
        metadata={"status": result["status"]},
    )
    return result


def preview(conn: sqlite3.Connection, settings: Settings, evidence_id: str, max_chars: int = 6000) -> dict[str, Any]:
    row = get_evidence(conn, evidence_id)
    path = _file_path(settings, row["project_id"], row["rel_path"])
    if not path.exists():
        return {"kind": "missing", "message": "The evidence file is missing from disk."}
    suffix = Path(row["filename"]).suffix.lower()
    mime = row["mime"]
    if mime.startswith("text/") or suffix in TEXT_SUFFIXES or mime in {"application/json", "application/xml", "application/javascript"}:
        raw = path.read_bytes()[: 256 * 1024]
        text = raw.decode("utf-8", errors="replace")
        return {"kind": "text", "text": text[:max_chars], "truncated": len(text) > max_chars or path.stat().st_size > 256 * 1024}
    if mime in {"image/png", "image/jpeg", "image/gif", "image/webp"} and path.stat().st_size <= 5 * 1024 * 1024:
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return {"kind": "image", "data_url": f"data:{mime};base64,{encoded}"}
    return {"kind": "binary", "message": "No inline preview is available for this file type."}


def read_bytes(settings: Settings, evidence: dict[str, Any]) -> bytes:
    path = _file_path(settings, evidence["project_id"], evidence["rel_path"])
    if not path.exists():
        raise ApiError(404, "evidence_file_missing", "The evidence file is missing from disk.")
    return path.read_bytes()


def create_derived(
    conn: sqlite3.Connection,
    settings: Settings,
    evidence_id: str,
    *,
    notes: str = "",
    filename: str | None = None,
    text_content: str | None = None,
    execution: Any = None,
) -> dict[str, Any]:
    original = get_evidence(conn, evidence_id)
    if text_content is not None:
        content = text_content.encode("utf-8")
        derived_name = filename or f"derived-{Path(original['filename']).suffix or '.txt'}"
        if not Path(derived_name).suffix:
            derived_name += ".txt"
        mime = "text/plain"
    else:
        content = read_bytes(settings, original)
        derived_name = filename or f"copy-{original['filename']}"
        mime = original["mime"]
    return ingest(
        conn,
        settings,
        original["project_id"],
        filename=derived_name,
        content=content,
        mime=mime,
        source="derived",
        finding_id=original["finding_id"],
        kind="derived",
        derived_from=evidence_id,
        notes=notes,
        execution=execution,
    )


def delete_evidence(conn: sqlite3.Connection, settings: Settings, evidence_id: str) -> None:
    row = get_evidence(conn, evidence_id)
    try:
        path = _file_path(settings, row["project_id"], row["rel_path"])
        if path.exists():
            path.unlink()
    except (OSError, ValueError):
        pass
    conn.execute("DELETE FROM evidence WHERE id = ?", (evidence_id,))
    conn.commit()
    audit.record(conn, "user", "evidence.deleted", "evidence", evidence_id, project_id=row["project_id"])
