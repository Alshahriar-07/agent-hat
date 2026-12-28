"""Project-scoped terminal sessions: ConPTY via pywinpty when available, pipe fallback otherwise."""

from __future__ import annotations

import asyncio
import base64
import os
import stat
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator

from ..config import Settings
from ..errors import ApiError, not_found, validation_error
from ..security.paths import safe_join
from ..utils import new_id, utcnow
from . import audit, projects as projects_svc

SHELLS: dict[str, list[str]] = {
    "powershell": ["powershell.exe", "-NoLogo", "-NoProfile"],
    "cmd": ["cmd.exe", "/Q"],
    "wsl": ["wsl.exe"],
}
BACKLOG_LIMIT = 64 * 1024


@dataclass
class TerminalSession:
    id: str
    project_id: str
    shell: str
    title: str
    cwd: Path
    mode: str
    created_at: str
    status: str = "running"
    pty: Any = None
    proc: subprocess.Popen | None = None
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    loop: asyncio.AbstractEventLoop | None = None
    backlog: bytes = b""
    _closed: bool = False
    _reader: threading.Thread | None = None

    def info(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "shell": self.shell,
            "title": self.title,
            "cwd": str(self.cwd),
            "mode": self.mode,
            "status": self.status,
            "created_at": self.created_at,
        }

    def push(self, chunk: bytes | None) -> None:
        if self.loop is None:
            return
        try:
            self.loop.call_soon_threadsafe(self._put, chunk)
        except RuntimeError:
            pass

    def _put(self, chunk: bytes | None) -> None:
        if chunk is None:
            self.status = "exited"
            try:
                self.queue.put_nowait(None)
            except asyncio.QueueFull:
                pass
            return
        if not chunk:
            return
        self.backlog = (self.backlog + chunk)[-BACKLOG_LIMIT:]
        try:
            self.queue.put_nowait(chunk)
        except asyncio.QueueFull:
            try:
                self.queue.get_nowait()
                self.queue.put_nowait(chunk)
            except Exception:
                pass


def _try_spawn_pty(command: list[str], cwd: Path, cols: int, rows: int):
    if os.name != "nt":
        return None
    try:
        from winpty import PtyProcess
    except Exception:
        return None
    try:
        pty = PtyProcess.spawn(command, cwd=str(cwd), dimensions=(rows, cols))
        return pty
    except Exception:
        return None


class TerminalService:
    def __init__(self, settings: Settings, execution: Any = None) -> None:
        self.settings = settings
        self.execution = execution
        self._sessions: dict[str, TerminalSession] = {}

    def _emit(self, session: TerminalSession, event_type: str, summary: str, status: str = "info") -> None:
        if self.execution is None:
            return
        try:
            self.execution.emit(
                event_type,
                summary,
                payload={
                    "session_id": session.id,
                    "shell": session.shell,
                    "mode": session.mode,
                    "title": session.title,
                    "status": session.status,
                },
                project_id=session.project_id,
                status=status,
                source="terminal",
            )
        except Exception:  # noqa: BLE001 - live events must never break terminal actions
            pass

    def _workspace(self, project_id: str) -> Path:
        try:
            workspace = safe_join(self.settings.projects_dir, project_id, "workspace")
        except ValueError as exc:
            raise validation_error("Invalid project id.") from exc
        workspace.mkdir(parents=True, exist_ok=True)
        return workspace

    def create(
        self, conn, project_id: str, shell: str = "powershell", cols: int = 100, rows: int = 30
    ) -> dict[str, Any]:
        project = projects_svc.get_project(conn, project_id)
        if shell not in SHELLS:
            raise validation_error(f"Unsupported shell. Use one of: {', '.join(SHELLS)}")
        cols = max(20, min(int(cols), 400))
        rows = max(5, min(int(rows), 200))
        cwd = self._workspace(project_id)
        command = list(SHELLS[shell])
        session_id = new_id("trm")
        loop = asyncio.get_running_loop()
        pty = _try_spawn_pty(command, cwd, cols, rows)
        if pty is not None:
            session = TerminalSession(
                id=session_id,
                project_id=project_id,
                shell=shell,
                title=f"{project['name']} · {shell}",
                cwd=cwd,
                mode="pty",
                created_at=utcnow(),
                pty=pty,
                loop=loop,
            )

            def _read_pty() -> None:
                try:
                    while True:
                        data = pty.read(4096)
                        if not data:
                            if not pty.isalive():
                                break
                            continue
                        if isinstance(data, str):
                            data = data.encode("utf-8", errors="replace")
                        session.push(data)
                except Exception:
                    pass
                finally:
                    session.push(None)

            session._reader = threading.Thread(target=_read_pty, name=f"pty-{session_id}", daemon=True)
        else:
            creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
            try:
                proc = subprocess.Popen(
                    command,
                    cwd=str(cwd),
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    bufsize=0,
                    creationflags=creationflags,
                )
            except OSError as exc:
                raise ApiError(500, "terminal_spawn_failed", f"Could not start {shell}: {exc}") from exc
            session = TerminalSession(
                id=session_id,
                project_id=project_id,
                shell=shell,
                title=f"{project['name']} · {shell}",
                cwd=cwd,
                mode="pipe",
                created_at=utcnow(),
                proc=proc,
                loop=loop,
            )

            def _read_pipe() -> None:
                assert proc.stdout is not None
                try:
                    while True:
                        chunk = proc.stdout.read(4096)
                        if not chunk:
                            break
                        session.push(chunk)
                except Exception:
                    pass
                finally:
                    session.push(None)

            session._reader = threading.Thread(target=_read_pipe, name=f"pipe-{session_id}", daemon=True)

        self._sessions[session_id] = session
        session._reader.start()
        audit.record(
            conn,
            "user",
            "terminal.session_opened",
            "terminal_session",
            session_id,
            project_id=project_id,
            metadata={"shell": shell, "mode": session.mode},
        )
        self._emit(session, "terminal.session_started", f"Terminal started: {shell} ({session.mode})", "success")
        return session.info()

    def list(self, project_id: str | None = None) -> list[dict[str, Any]]:
        sessions = list(self._sessions.values())
        if project_id:
            sessions = [s for s in sessions if s.project_id == project_id]
        return [s.info() for s in sessions]

    def get(self, session_id: str) -> TerminalSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise not_found("Terminal session", session_id)
        return session

    def write(self, session_id: str, data: str) -> None:
        session = self.get(session_id)
        if session.status != "running":
            raise ApiError(409, "session_closed", "The terminal session has exited.")
        if len(data) > 64 * 1024:
            raise validation_error("Input chunk is too large.")
        try:
            if session.mode == "pty" and session.pty is not None:
                session.pty.write(data)
            elif session.proc is not None and session.proc.stdin is not None:
                session.proc.stdin.write(data.encode("utf-8"))
                session.proc.stdin.flush()
        except OSError as exc:
            raise ApiError(409, "session_closed", f"Could not write to the terminal: {exc}") from exc

    def resize(self, session_id: str, cols: int, rows: int) -> None:
        session = self.get(session_id)
        cols = max(20, min(int(cols), 400))
        rows = max(5, min(int(rows), 200))
        if session.mode == "pty" and session.pty is not None:
            try:
                session.pty.setwinsize(rows, cols)
            except Exception:
                pass

    def _terminate(self, session: TerminalSession) -> None:
        try:
            if session.pty is not None:
                try:
                    session.pty.close(force=True)
                except Exception:
                    pass
                session.pty = None
            proc = session.proc
            if proc is not None and proc.poll() is None:
                if os.name == "nt":
                    try:
                        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=10)
                    except (OSError, subprocess.SubprocessError):
                        try:
                            proc.kill()
                        except OSError:
                            pass
                else:
                    try:
                        proc.terminate()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=3)
                except Exception:
                    try:
                        proc.kill()
                    except OSError:
                        pass
            session.status = "closed"
        except Exception:
            session.status = "closed"

    def close(self, session_id: str) -> None:
        session = self.get(session_id)
        self._terminate(session)
        self._sessions.pop(session_id, None)
        self._emit(session, "terminal.session_closed", f"Terminal closed: {session.shell}", "success")

    def close_all(self) -> None:
        for session in list(self._sessions.values()):
            self._terminate(session)
            self._emit(session, "terminal.session_closed", f"Terminal closed: {session.shell}", "success")
        self._sessions.clear()

    async def stream(self, request: Any, session_id: str) -> AsyncIterator[str]:
        session = self.get(session_id)
        if session.backlog:
            payload = base64.b64encode(session.backlog).decode("ascii")
            yield f"event: output\ndata: {payload}\n\n"
        while True:
            if await request.is_disconnected():
                return
            try:
                chunk = await asyncio.wait_for(session.queue.get(), timeout=15.0)
            except asyncio.TimeoutError:
                yield ": ping\n\n"
                continue
            if chunk is None:
                yield 'event: exit\ndata: {"status":"exited"}\n\n'
                return
            payload = base64.b64encode(chunk).decode("ascii")
            yield f"event: output\ndata: {payload}\n\n"
