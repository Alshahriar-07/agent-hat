"""Tool execution broker: policy gate, approval gate, recorded execution."""

from __future__ import annotations

import asyncio
import contextlib
import os
import sqlite3
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx

from ..config import Settings
from ..db import Database
from ..security.policy import PolicyDecision, evaluate_tool_request
from ..security.scope import evaluate, normalize_target
from ..tools.registry import (
    DEFAULT_ENABLED_TOOLS,
    EXTERNAL_TOOLS,
    get_spec,
    external_command,
)
from ..tools.detection import detect_tool
from ..utils import dumps, loads, new_id, utcnow
from . import audit, findings as findings_svc, observations as observations_svc, projects as projects_svc
from . import settings as settings_svc
from .execution_events import ExecutionEventService

MAX_OUTPUT_CHUNKS = 300
OUTPUT_FLUSH_SECONDS = 0.15
OUTPUT_FLUSH_CHARS = 3500
OUTPUT_LINE_CHARS = 4000


class PolicyDenied(Exception):
    def __init__(self, decision: PolicyDecision, run_id: str | None = None) -> None:
        super().__init__(decision.reason)
        self.decision = decision
        self.run_id = run_id


class ApprovalRequired(Exception):
    def __init__(self, decision: PolicyDecision, run_id: str) -> None:
        super().__init__(decision.reason)
        self.decision = decision
        self.run_id = run_id


@dataclass
class ToolResult:
    ok: bool
    output: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    run_id: str | None = None
    approval_given: bool = False


@dataclass(frozen=True)
class ToolRequest:
    tool: str
    args: dict[str, Any]


def enabled_tools_for_project(conn: sqlite3.Connection, project_id: str) -> set[str]:
    raw = settings_svc.get(conn, f"project_tools.{project_id}", None)
    if isinstance(raw, list):
        return {str(name) for name in raw if isinstance(name, str)}
    return set(DEFAULT_ENABLED_TOOLS)


def set_enabled_tools(conn: sqlite3.Connection, project_id: str, names: list[str]) -> list[str]:
    projects_svc.get_project(conn, project_id)
    valid = set(get_spec_all())
    unknown = [name for name in names if name not in valid]
    if unknown:
        from ..errors import validation_error

        raise validation_error("Unknown tools: " + ", ".join(sorted(str(n) for n in unknown)))
    cleaned = sorted({str(name) for name in names})
    settings_svc.set_value(conn, f"project_tools.{project_id}", cleaned)
    audit.record(conn, "user", "project.tools_updated", "project", project_id, project_id=project_id, metadata={"enabled": cleaned})
    return cleaned


def get_spec_all() -> set[str]:
    from ..tools.registry import BUILTIN_TOOLS

    return set(BUILTIN_TOOLS)


def _target_hint(args: dict[str, Any]) -> str:
    for key in ("url", "host", "target", "title", "tool"):
        value = args.get(key)
        if value:
            text = str(value)
            if key == "tool":
                target = str(args.get("target") or "")
                return f"{text} {target}".strip()[:160]
            return text[:160]
    return ""


class ToolBroker:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        transport: httpx.AsyncBaseTransport | None = None,
        execution: ExecutionEventService | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.transport = transport
        self.execution = execution

    # --- live events ------------------------------------------------------

    def _emit(
        self,
        event_type: str,
        summary: str,
        *,
        payload: dict[str, Any],
        project_id: str | None,
        task_id: str | None,
        run_id: str | None,
        status: str = "info",
    ) -> None:
        if self.execution is None:
            return
        try:
            self.execution.emit(
                event_type,
                summary,
                payload=payload,
                project_id=project_id,
                task_id=task_id,
                execution_id=run_id,
                status=status,
                source="tool_broker",
            )
        except Exception:  # noqa: BLE001 - live events must never break execution
            pass

    @staticmethod
    def _output_preview(tool: str, output: dict[str, Any]) -> dict[str, Any]:
        if tool == "run_external_tool":
            return {
                "exit_code": output.get("exit_code"),
                "timed_out": output.get("timed_out"),
                "stdout_chars": len(str(output.get("stdout") or "")),
                "stderr_chars": len(str(output.get("stderr") or "")),
                "truncated": output.get("truncated"),
            }
        if tool == "http_request":
            return {
                "status": output.get("status"),
                "url": output.get("url"),
                "method": output.get("method"),
                "content_type": output.get("content_type"),
                "preview": str(output.get("body_preview") or "")[:600],
                "truncated": output.get("truncated"),
            }
        if tool == "dns_lookup":
            return {"host": output.get("host"), "addresses": output.get("addresses")}
        preview = dict(output)
        for key in list(preview):
            if isinstance(preview[key], str) and len(preview[key]) > 800:
                preview[key] = preview[key][:800] + "...(truncated)"
        return preview

    # --- policy -----------------------------------------------------------

    def precheck(self, conn: sqlite3.Connection, project_id: str, request: ToolRequest) -> PolicyDecision:
        spec = get_spec(request.tool)
        if spec is not None and request.tool == "run_external_tool":
            external_name = str(request.args.get("tool") or "")
            if external_name in EXTERNAL_TOOLS:
                ok = detect_tool(EXTERNAL_TOOLS[external_name]["binary"])["installed"]
                if not ok:
                    return PolicyDecision(False, False, "tool_not_installed", f"External tool '{external_name}' is not installed.")
        scope = projects_svc.active_scope_rules(conn, project_id)
        enabled = enabled_tools_for_project(conn, project_id)
        return evaluate_tool_request(spec=spec, scope=scope, enabled=enabled, args=request.args)

    # --- execution --------------------------------------------------------

    async def execute(
        self,
        *,
        project_id: str,
        task_id: str | None,
        step_id: str | None,
        request: ToolRequest,
        actor: str = "agent",
        approval_given: bool = False,
        reuse_run_id: str | None = None,
        rationale: str | None = None,
    ) -> ToolResult:
        conn = self.db.connect()
        try:
            projects_svc.get_project(conn, project_id)
            decision = self.precheck(conn, project_id, request)
            now = utcnow()
            clean_rationale = (rationale or "").strip()[:600] or None
            spec = get_spec(request.tool)
            risk_class = spec.risk_class if spec is not None else "unknown"
            target = _target_hint(request.args)

            if not decision.allowed:
                run_id = new_id("run")
                conn.execute(
                    "INSERT INTO tool_runs (id, task_id, step_id, project_id, tool_name, args, policy_decision, state, output, error, created_at, finished_at, rationale) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'denied', NULL, ?, ?, ?, ?)",
                    (run_id, task_id, step_id, project_id, request.tool, dumps(request.args), decision.code, decision.reason, now, now, clean_rationale),
                )
                conn.commit()
                audit.record(
                    conn,
                    actor,
                    "tool.denied",
                    "tool_run",
                    run_id,
                    decision="deny",
                    project_id=project_id,
                    metadata={"tool": request.tool, "code": decision.code, "task_id": task_id},
                )
                self._emit(
                    "tool.denied",
                    f"{request.tool} denied by policy: {decision.code}",
                    payload={
                        "run_id": run_id,
                        "tool": request.tool,
                        "args": request.args,
                        "code": decision.code,
                        "reason": decision.reason,
                        "risk_class": risk_class,
                    },
                    project_id=project_id,
                    task_id=task_id,
                    run_id=run_id,
                    status="denied",
                )
                raise PolicyDenied(decision, run_id)

            if decision.approval_required and not approval_given:
                run_id = new_id("run")
                conn.execute(
                    "INSERT INTO tool_runs (id, task_id, step_id, project_id, tool_name, args, policy_decision, state, output, error, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'approval_required', 'pending_approval', NULL, ?, ?)",
                    (run_id, task_id, step_id, project_id, request.tool, dumps(request.args), decision.reason, now),
                )
                conn.commit()
                audit.record(
                    conn,
                    actor,
                    "tool.approval_requested",
                    "tool_run",
                    run_id,
                    decision="pending",
                    project_id=project_id,
                    metadata={"tool": request.tool, "task_id": task_id},
                )
                raise ApprovalRequired(decision, run_id)

            if reuse_run_id:
                run_id = reuse_run_id
                conn.execute(
                    "UPDATE tool_runs SET state = 'running', policy_decision = 'approved', started_at = ?, error = NULL, rationale = COALESCE(?, rationale) WHERE id = ?",
                    (now, clean_rationale, run_id),
                )
            else:
                run_id = new_id("run")
                conn.execute(
                    "INSERT INTO tool_runs (id, task_id, step_id, project_id, tool_name, args, policy_decision, state, created_at, started_at, rationale) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?)",
                    (
                        run_id,
                        task_id,
                        step_id,
                        project_id,
                        request.tool,
                        dumps(request.args),
                        "approved" if decision.approval_required else "allowed",
                        now,
                        now,
                        clean_rationale,
                    ),
                )
            conn.commit()
        finally:
            conn.close()

        self._emit(
            "tool.started",
            f"{request.tool} started" + (f": {target}" if target else ""),
            payload={
                "run_id": run_id,
                "tool": request.tool,
                "args": request.args,
                "target": target,
                "rationale": clean_rationale or "",
                "risk_class": risk_class,
            },
            project_id=project_id,
            task_id=task_id,
            run_id=run_id,
            status="running",
        )

        output: dict[str, Any] = {}
        error: str | None = None
        started = time.monotonic()
        output_batcher = self._make_output_batcher(project_id, task_id, run_id, request.tool)
        try:
            output = await self._dispatch(
                project_id=project_id,
                task_id=task_id,
                request=request,
                on_output=output_batcher,
            )
        except Exception as exc:  # noqa: BLE001 - untrusted execution error path
            error = str(exc) or exc.__class__.__name__
        duration_ms = int((time.monotonic() - started) * 1000)

        conn = self.db.connect()
        try:
            finished = utcnow()
            if error is None:
                conn.execute(
                    "UPDATE tool_runs SET state = 'completed', output = ?, finished_at = ? WHERE id = ?",
                    (dumps(output), finished, run_id),
                )
            else:
                conn.execute(
                    "UPDATE tool_runs SET state = 'failed', output = ?, error = ?, finished_at = ? WHERE id = ?",
                    (dumps(output), error[:2000], finished, run_id),
                )
            conn.commit()
            audit.record(
                conn,
                actor,
                "tool.executed",
                "tool_run",
                run_id,
                decision="allow" if error is None else "deny",
                project_id=project_id,
                metadata={"tool": request.tool, "ok": error is None, "approval_given": approval_given, "task_id": task_id},
            )
        finally:
            conn.close()

        if error is None:
            preview = self._output_preview(request.tool, output)
            summary = f"{request.tool} completed" + (f": {target}" if target else "")
            if request.tool == "run_external_tool" and preview.get("exit_code") is not None:
                summary += f" (exit {preview.get('exit_code')})"
            elif request.tool == "http_request" and preview.get("status") is not None:
                summary += f" (HTTP {preview.get('status')})"
            self._emit(
                "tool.completed",
                summary,
                payload={
                    "run_id": run_id,
                    "tool": request.tool,
                    "ok": True,
                    "duration_ms": duration_ms,
                    "exit_code": preview.get("exit_code"),
                    "timed_out": preview.get("timed_out"),
                    "output": preview,
                    "rationale": clean_rationale or "",
                },
                project_id=project_id,
                task_id=task_id,
                run_id=run_id,
                status="success",
            )
            self._emit_tool_side_effects(request.tool, output, project_id, task_id, run_id)
        else:
            self._emit(
                "tool.failed",
                f"{request.tool} failed: {error[:160]}",
                payload={
                    "run_id": run_id,
                    "tool": request.tool,
                    "ok": False,
                    "error": error[:1000],
                    "duration_ms": duration_ms,
                    "rationale": clean_rationale or "",
                },
                project_id=project_id,
                task_id=task_id,
                run_id=run_id,
                status="failed",
            )

        return ToolResult(ok=error is None, output=output, error=error, run_id=run_id, approval_given=approval_given)

    def _emit_tool_side_effects(
        self,
        tool: str,
        output: dict[str, Any],
        project_id: str,
        task_id: str | None,
        run_id: str,
    ) -> None:
        if self.execution is None:
            return
        try:
            if tool == "create_finding_draft" and output.get("finding_id"):
                self.execution.emit(
                    "finding.created",
                    f"Finding draft created: {output.get('title') or output.get('finding_id')}",
                    payload={
                        "finding_id": output.get("finding_id"),
                        "title": output.get("title"),
                        "severity": output.get("severity"),
                        "status": output.get("status"),
                        "actor": "agent",
                    },
                    project_id=project_id,
                    task_id=task_id,
                    execution_id=run_id,
                    status="success",
                    source="tool_broker",
                )
            elif tool == "save_observation" and output.get("observation_id"):
                self.execution.emit(
                    "observation.created",
                    f"Observation saved: {output.get('title') or output.get('observation_id')}",
                    payload={
                        "observation_id": output.get("observation_id"),
                        "title": output.get("title"),
                        "scope_status": output.get("scope_status"),
                        "source": "agent",
                    },
                    project_id=project_id,
                    task_id=task_id,
                    execution_id=run_id,
                    status="success",
                    source="tool_broker",
                )
        except Exception:  # noqa: BLE001
            pass

    def _make_output_batcher(
        self,
        project_id: str,
        task_id: str | None,
        run_id: str,
        tool: str,
    ) -> Callable[[str, str, bool], None] | None:
        """Return a callback that turns streamed lines into bounded tool.output events."""
        if self.execution is None:
            return None
        state = {"chunks": 0, "truncated": False}

        def on_output(stream: str, text: str, truncated: bool = False) -> None:
            if truncated:
                if state["truncated"]:
                    return
                state["truncated"] = True
                self._emit(
                    "tool.output",
                    f"{tool}: {stream} output truncated in live view",
                    payload={
                        "run_id": run_id,
                        "tool": tool,
                        "stream": stream,
                        "text": text,
                        "chunk": state["chunks"],
                        "truncated": True,
                    },
                    project_id=project_id,
                    task_id=task_id,
                    run_id=run_id,
                    status="warning",
                )
                return
            state["chunks"] += 1
            clean = text[:OUTPUT_LINE_CHARS]
            self._emit(
                "tool.output",
                f"{tool} {stream}: {clean.splitlines()[0][:120] if clean else ''}",
                payload={
                    "run_id": run_id,
                    "tool": tool,
                    "stream": stream,
                    "text": clean,
                    "chunk": state["chunks"],
                    "truncated": False,
                },
                project_id=project_id,
                task_id=task_id,
                run_id=run_id,
                status="running",
            )

        return on_output

    async def _dispatch(
        self,
        *,
        project_id: str,
        task_id: str | None,
        request: ToolRequest,
        on_output: Callable[[str, str, bool], None] | None = None,
    ) -> dict[str, Any]:
        args = request.args
        if request.tool == "http_request":
            return await self._http_request(args)
        if request.tool == "dns_lookup":
            return await self._dns_lookup(args)
        if request.tool == "save_observation":
            return self._save_observation(project_id, task_id, args)
        if request.tool == "create_finding_draft":
            return self._create_finding_draft(project_id, task_id, args)
        if request.tool == "update_note":
            return self._update_note(project_id, args)
        if request.tool == "run_external_tool":
            return await self._run_external_tool(project_id, args, on_output=on_output)
        raise ValueError(f"Tool '{request.tool}' has no implementation.")

    async def _http_request(self, args: dict[str, Any]) -> dict[str, Any]:
        url = str(args.get("url") or "")
        method = str(args.get("method") or "GET").upper()
        max_bytes = int(args.get("max_bytes") or 65536)
        max_bytes = max(256, min(max_bytes, 200000))
        client_kwargs: dict[str, Any] = {"timeout": httpx.Timeout(15.0, connect=8.0), "follow_redirects": False}
        if self.transport is not None:
            client_kwargs["transport"] = self.transport
        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                if method == "HEAD":
                    response = await client.head(url, headers={"User-Agent": "AgentHat-Research/0.1"})
                    body = b""
                else:
                    async with client.stream("GET", url, headers={"User-Agent": "AgentHat-Research/0.1"}) as response:
                        chunks: list[bytes] = []
                        total = 0
                        async for chunk in response.aiter_bytes():
                            chunks.append(chunk)
                            total += len(chunk)
                            if total >= max_bytes:
                                break
                        body = b"".join(chunks)[:max_bytes]
        except httpx.TimeoutException as exc:
            raise RuntimeError("HTTP request timed out.") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"HTTP request failed: {exc.__class__.__name__}") from exc
        content_type = response.headers.get("content-type", "")
        text = body.decode("utf-8", errors="replace")
        headers = {
            key: value
            for key, value in response.headers.items()
            if key.lower() in {"content-type", "content-length", "server", "location", "x-powered-by"}
        }
        return {
            "url": url,
            "status": response.status_code,
            "method": method,
            "headers": headers,
            "content_type": content_type,
            "body_preview": text,
            "truncated": len(body) >= max_bytes,
        }

    async def _dns_lookup(self, args: dict[str, Any]) -> dict[str, Any]:
        host = str(args.get("host") or "")
        target = normalize_target(host)
        if target is None:
            raise ValueError("Invalid hostname.")
        lookup_host = target.host

        def _resolve() -> list[str]:
            import socket

            infos = socket.getaddrinfo(lookup_host, None, proto=socket.IPPROTO_TCP)
            return sorted({info[4][0] for info in infos})

        try:
            addresses = await asyncio.to_thread(_resolve)
        except OSError as exc:
            raise RuntimeError(f"DNS lookup failed: {exc}") from exc
        return {"host": lookup_host, "addresses": addresses}

    def _save_observation(self, project_id: str, task_id: str | None, args: dict[str, Any]) -> dict[str, Any]:
        conn = self.db.connect()
        try:
            obs = observations_svc.create_observation(
                conn,
                project_id,
                title=str(args.get("title") or "Observation"),
                summary=str(args.get("summary") or ""),
                target=str(args.get("target") or ""),
                data=args.get("data") if isinstance(args.get("data"), dict) else {},
                source="agent",
                task_id=task_id,
                actor="agent",
            )
            return {
                "observation_id": obs["id"],
                "title": obs["title"],
                "scope_status": obs["scope_status"],
            }
        finally:
            conn.close()

    def _create_finding_draft(self, project_id: str, task_id: str | None, args: dict[str, Any]) -> dict[str, Any]:
        conn = self.db.connect()
        try:
            finding = findings_svc.create_finding(
                conn,
                project_id,
                {
                    "title": str(args.get("title") or "Untitled finding"),
                    "category": str(args.get("category") or ""),
                    "severity": str(args.get("severity") or "info"),
                    "confidence": str(args.get("confidence") or "low"),
                    "asset": str(args.get("asset") or ""),
                    "description": str(args.get("description") or ""),
                    "impact": str(args.get("impact") or ""),
                    "remediation": str(args.get("remediation") or ""),
                    "status": "draft",
                },
                actor="agent",
                task_id=task_id,
            )
            return {
                "finding_id": finding["id"],
                "title": finding["title"],
                "severity": finding["severity"],
                "status": finding["status"],
            }
        finally:
            conn.close()

    def _update_note(self, project_id: str, args: dict[str, Any]) -> dict[str, Any]:
        conn = self.db.connect()
        try:
            title = str(args.get("title") or "").strip()
            if not title:
                raise ValueError("Note title is required.")
            content = str(args.get("content") or "")
            row = conn.execute(
                "SELECT id FROM notes WHERE project_id = ? AND title = ?", (project_id, title)
            ).fetchone()
            if row is None:
                note = projects_svc.create_note(conn, project_id, title, content)
            else:
                note = projects_svc.update_note(conn, row["id"], {"content": content})
            return {"note_id": note["id"], "title": note["title"]}
        finally:
            conn.close()

    async def _run_external_tool(
        self,
        project_id: str,
        args: dict[str, Any],
        on_output: Callable[[str, str, bool], None] | None = None,
    ) -> dict[str, Any]:
        tool = str(args.get("tool") or "")
        target = str(args.get("target") or "")
        meta = EXTERNAL_TOOLS.get(tool)
        if meta is None:
            raise ValueError(f"External tool '{tool}' is not allowlisted.")
        detected = detect_tool(meta["binary"])
        if not detected["installed"]:
            raise RuntimeError(f"External tool '{tool}' is not installed.")
        command = external_command(tool, target)
        workspace = self.settings.projects_dir / project_id / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        env = {
            "PATH": os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "HOME": str(workspace),
            "TEMP": os.environ.get("TEMP", ""),
            "TMP": os.environ.get("TMP", ""),
        }
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        try:
            proc = await asyncio.create_subprocess_exec(
                *command,
                cwd=str(workspace),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=creationflags,
                limit=1024 * 1024,
            )
        except OSError as exc:
            raise RuntimeError(f"Could not start {tool}: {exc}") from exc

        limit = 100_000
        buffers: dict[str, bytearray] = {"stdout": bytearray(), "stderr": bytearray()}
        totals = {"stdout": 0, "stderr": 0}
        pending: dict[str, list[str]] = {"stdout": [], "stderr": []}
        state = {"chunks": 0, "truncated": False}

        def flush() -> None:
            if on_output is None:
                for name in pending:
                    pending[name].clear()
                return
            for name in ("stdout", "stderr"):
                lines = pending[name]
                if not lines:
                    continue
                text = "\n".join(lines)[:OUTPUT_LINE_CHARS]
                lines.clear()
                if state["chunks"] >= MAX_OUTPUT_CHUNKS:
                    if not state["truncated"]:
                        state["truncated"] = True
                        on_output(
                            name,
                            "[live output truncated: more output is stored in the tool run]",
                            True,
                        )
                    continue
                state["chunks"] += 1
                on_output(name, text, False)

        def add_line(name: str, line: str) -> None:
            if on_output is None:
                return
            if state["chunks"] >= MAX_OUTPUT_CHUNKS:
                flush()
                return
            pending[name].append(line)
            if len(pending[name]) >= 40 or sum(len(item) for item in pending[name]) >= OUTPUT_FLUSH_CHARS:
                flush()

        async def read_stream(reader: asyncio.StreamReader | None, name: str) -> None:
            if reader is None:
                return
            buf = buffers[name]
            try:
                while True:
                    raw = await reader.readline()
                    if not raw:
                        break
                    totals[name] += len(raw)
                    if len(buf) < limit:
                        buf.extend(raw[: limit - len(buf)])
                    add_line(name, raw.decode("utf-8", errors="replace").rstrip("\r\n")[:OUTPUT_LINE_CHARS])
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - a broken pipe must not lose the run
                pass

        async def flush_loop() -> None:
            try:
                while True:
                    await asyncio.sleep(OUTPUT_FLUSH_SECONDS)
                    flush()
            except asyncio.CancelledError:
                return

        stdout_task = asyncio.create_task(read_stream(proc.stdout, "stdout"))
        stderr_task = asyncio.create_task(read_stream(proc.stderr, "stderr"))
        flush_task = asyncio.create_task(flush_loop())
        timed_out = False
        try:
            try:
                await asyncio.wait_for(proc.wait(), timeout=120.0)
            except asyncio.TimeoutError:
                timed_out = True
                await self._kill_tree(proc.pid)
                try:
                    await asyncio.wait_for(proc.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        proc.kill()
        finally:
            try:
                await asyncio.wait_for(
                    asyncio.gather(stdout_task, stderr_task, return_exceptions=True), timeout=5.0
                )
            except asyncio.TimeoutError:
                stdout_task.cancel()
                stderr_task.cancel()
            flush_task.cancel()
            with contextlib.suppress(BaseException):
                await flush_task
            flush()

        return {
            "tool": tool,
            "command": command,
            "exit_code": proc.returncode,
            "timed_out": timed_out,
            "stdout": bytes(buffers["stdout"]).decode("utf-8", errors="replace"),
            "stderr": bytes(buffers["stderr"]).decode("utf-8", errors="replace"),
            "truncated": totals["stdout"] > limit or totals["stderr"] > limit,
        }

    async def _kill_tree(self, pid: int) -> None:
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=15)
            except (OSError, subprocess.SubprocessError):
                pass
        else:
            try:
                os.killpg(os.getpgid(pid), 9)
            except OSError:
                pass
