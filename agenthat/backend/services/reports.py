"""Report drafting, validation, review, and Markdown/PDF export."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from ..errors import ApiError, not_found, validation_error
from ..utils import dumps, loads, new_id, utcnow
from . import audit, findings as findings_svc, projects as projects_svc

REPORT_STATUSES = {"draft", "reviewed", "exported"}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    finding_ids = loads(row["finding_ids"], []) or []
    findings: list[dict[str, Any]] = []
    for finding_id in finding_ids:
        found = conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone()
        if found is not None:
            findings.append(findings_svc._dict(found))
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "title": row["title"],
        "status": row["status"],
        "content": row["content"],
        "reviewed": bool(row["reviewed"]),
        "finding_ids": finding_ids,
        "issues": validation_issues(findings),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def validation_issues(findings: list[dict[str, Any]]) -> list[str]:
    issues: list[str] = []
    if not findings:
        issues.append("The report has no findings.")
    for finding in findings:
        title = finding.get("title") or finding.get("id")
        if finding.get("status") in {"draft", "needs_review"}:
            issues.append(f"Finding '{title}' is not confirmed by the user.")
        if not str(finding.get("description") or "").strip():
            issues.append(f"Finding '{title}' has no description.")
        if not str(finding.get("impact") or "").strip():
            issues.append(f"Finding '{title}' has no impact statement.")
        if not str(finding.get("remediation") or "").strip():
            issues.append(f"Finding '{title}' has no remediation.")
    return issues


def build_markdown(project: dict[str, Any], title: str, findings: list[dict[str, Any]]) -> str:
    ordered = sorted(findings, key=lambda f: SEVERITY_ORDER.get(f.get("severity", "info"), 9))
    lines: list[str] = [f"# {title}", ""]
    lines.append(f"- **Project:** {project.get('name', '')}")
    if project.get("program"):
        lines.append(f"- **Program:** {project.get('program')}")
    lines.append(f"- **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append(f"- **Findings:** {len(ordered)}")
    lines.append("")
    if project.get("description"):
        lines.append("## Engagement Summary")
        lines.append("")
        lines.append(str(project["description"]))
        lines.append("")
    lines.append("## Findings Overview")
    lines.append("")
    lines.append("| Severity | Confidence | Status | Title |")
    lines.append("| --- | --- | --- | --- |")
    for finding in ordered:
        lines.append(
            f"| {str(finding.get('severity', 'info')).capitalize()} | {str(finding.get('confidence', 'low')).capitalize()} | "
            f"{finding.get('status_label', finding.get('status', ''))} | {finding.get('title', '')} |"
        )
    lines.append("")
    for index, finding in enumerate(ordered, start=1):
        lines.append(f"## {index}. {finding.get('title', 'Untitled')}")
        lines.append("")
        lines.append(f"- **Severity:** {str(finding.get('severity', 'info')).capitalize()}")
        lines.append(f"- **Confidence:** {str(finding.get('confidence', 'low')).capitalize()}")
        lines.append(f"- **Status:** {finding.get('status_label', finding.get('status', ''))}")
        if finding.get("asset"):
            lines.append(f"- **Asset:** {finding['asset']}")
        if finding.get("category"):
            lines.append(f"- **Category:** {finding['category']}")
        lines.append("")
        lines.append("### Description")
        lines.append("")
        lines.append(str(finding.get("description") or "_Not provided._"))
        lines.append("")
        lines.append("### Impact")
        lines.append("")
        lines.append(str(finding.get("impact") or "_Not provided._"))
        lines.append("")
        lines.append("### Remediation")
        lines.append("")
        lines.append(str(finding.get("remediation") or "_Not provided._"))
        lines.append("")
        refs = finding.get("refs") or []
        if refs:
            lines.append("### References")
            lines.append("")
            for ref in refs:
                lines.append(f"- {ref}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def get_report(conn: sqlite3.Connection, report_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise not_found("Report", report_id)
    return _dict(conn, row)


def list_reports(conn: sqlite3.Connection, project_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    if project_id:
        rows = conn.execute(
            "SELECT * FROM reports WHERE project_id = ? ORDER BY updated_at DESC, rowid DESC LIMIT ?",
            (project_id, max(1, min(limit, 500))),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM reports ORDER BY updated_at DESC, rowid DESC LIMIT ?", (max(1, min(limit, 500)),)
        ).fetchall()
    return [_dict(conn, row) for row in rows]


def generate(
    conn: sqlite3.Connection, project_id: str, finding_ids: list[str] | None = None, title: str | None = None
) -> dict[str, Any]:
    project = projects_svc.get_project(conn, project_id)
    if finding_ids:
        found: list[dict[str, Any]] = []
        for finding_id in finding_ids:
            try:
                finding = findings_svc.get_finding(conn, finding_id)
            except ApiError as exc:
                raise validation_error(f"Unknown finding: {finding_id}") from exc
            if finding["project_id"] != project_id:
                raise validation_error(f"Finding {finding_id} does not belong to this project.")
            found.append(finding)
    else:
        found = [
            finding
            for finding in findings_svc.list_findings(conn, project_id=project_id, limit=1000)
            if finding["status"] not in {"draft", "needs_review", "not_applicable", "duplicate"}
        ]
        if not found:
            found = findings_svc.list_findings(conn, project_id=project_id, limit=1000)
    if not found:
        raise validation_error("No findings are available for a report. Create or select findings first.")
    report_title = (title or "").strip() or f"{project['name']} - Security Research Report"
    content = build_markdown(project, report_title, found)
    now = utcnow()
    report_id = new_id("rep")
    conn.execute(
        "INSERT INTO reports (id, project_id, title, status, content, reviewed, finding_ids, created_at, updated_at) "
        "VALUES (?, ?, ?, 'draft', ?, 0, ?, ?, ?)",
        (report_id, project_id, report_title, content, dumps([f["id"] for f in found]), now, now),
    )
    conn.commit()
    audit.record(
        conn,
        "user",
        "report.generated",
        "report",
        report_id,
        project_id=project_id,
        metadata={"findings": len(found)},
    )
    return get_report(conn, report_id)


def update_report(conn: sqlite3.Connection, report_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise not_found("Report", report_id)
    title = changes.get("title")
    content = changes.get("content")
    if title is not None:
        title = str(title).strip()
        if not title:
            raise validation_error("Report title cannot be empty.")
    changed = False
    new_title = title if title is not None else row["title"]
    new_content = content if content is not None else row["content"]
    if new_title != row["title"] or new_content != row["content"]:
        changed = True
    # Editing resets the review flag: the user must review the changed text again.
    conn.execute(
        "UPDATE reports SET title = ?, content = ?, status = 'draft', reviewed = 0, updated_at = ? WHERE id = ?",
        (new_title, str(new_content), utcnow(), report_id),
    )
    conn.commit()
    if changed:
        audit.record(conn, "user", "report.edited", "report", report_id, project_id=row["project_id"])
    return get_report(conn, report_id)


def mark_reviewed(conn: sqlite3.Connection, report_id: str, reviewed: bool = True) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise not_found("Report", report_id)
    if reviewed:
        report = _dict(conn, row)
        if report["issues"]:
            raise ApiError(
                422,
                "report_incomplete",
                "Fix the validation issues before marking the report reviewed.",
                {"issues": report["issues"]},
            )
    conn.execute(
        "UPDATE reports SET reviewed = ?, status = ?, updated_at = ? WHERE id = ?",
        (1 if reviewed else 0, "reviewed" if reviewed else "draft", utcnow(), report_id),
    )
    conn.commit()
    audit.record(
        conn,
        "user",
        "report.reviewed" if reviewed else "report.review_unset",
        "report",
        report_id,
        project_id=row["project_id"],
    )
    return get_report(conn, report_id)


def _pdf_bytes(title: str, content: str) -> bytes:
    from fpdf import FPDF

    def latin(value: str) -> str:
        return value.encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 8, text=latin(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 10)
    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if line.startswith("|"):
            # Skip markdown table separator rows.
            if set(line.replace("|", "").replace("-", "").replace(" ", "")) == set():
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            pdf.multi_cell(0, 5, text=latin("  |  ".join(cells)), new_x="LMARGIN", new_y="NEXT")
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            text = line.lstrip("#").strip()
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 13 if level <= 2 else 11)
            pdf.multi_cell(0, 6, text=latin(text), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 10)
            continue
        if not line:
            pdf.ln(2)
            continue
        pdf.multi_cell(0, 5, text=latin(line), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def export(conn: sqlite3.Connection, report_id: str, fmt: str = "md") -> tuple[str, bytes, str]:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise not_found("Report", report_id)
    report = _dict(conn, row)
    if not report["reviewed"]:
        raise ApiError(409, "not_reviewed", "Mark the report as reviewed before export.")
    if report["issues"]:
        raise ApiError(422, "report_incomplete", "Report has validation issues.", {"issues": report["issues"]})
    fmt = (fmt or "md").lower()
    slug = "".join(ch if ch.isalnum() else "-" for ch in report["title"].lower()).strip("-")[:60] or "report"
    if fmt == "md":
        data = report["content"].encode("utf-8")
        media_type = "text/markdown; charset=utf-8"
        filename = f"{slug}.md"
    elif fmt == "pdf":
        data = _pdf_bytes(report["title"], report["content"])
        media_type = "application/pdf"
        filename = f"{slug}.pdf"
    else:
        raise validation_error("Unsupported export format. Use 'md' or 'pdf'.")
    conn.execute("UPDATE reports SET status = 'exported', updated_at = ? WHERE id = ?", (utcnow(), report_id))
    conn.commit()
    audit.record(
        conn,
        "user",
        "report.exported",
        "report",
        report_id,
        project_id=row["project_id"],
        metadata={"format": fmt, "bytes": len(data)},
    )
    return filename, data, media_type


def delete_report(conn: sqlite3.Connection, report_id: str) -> None:
    row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        raise not_found("Report", report_id)
    conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    conn.commit()
    audit.record(conn, "user", "report.deleted", "report", report_id, project_id=row["project_id"])
