"""Workspace file activity watcher: polling snapshots of project workspace folders."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from ..config import Settings
from ..db import Database
from .execution_events import ExecutionEventService

Snapshot = dict[str, tuple[int, int]]


class ProjectFileWatcher:
    """Poll project workspace folders and emit file.created|modified|deleted events."""

    def __init__(
        self,
        db: Database,
        settings: Settings,
        execution: ExecutionEventService,
        *,
        interval: float = 2.0,
        max_files: int = 5000,
    ) -> None:
        self.db = db
        self.settings = settings
        self.execution = execution
        self.interval = interval
        self.max_files = max_files
        self._snapshots: dict[str, Snapshot] = {}
        self._warned: set[str] = set()
        self._task: asyncio.Task | None = None
        self._stop: asyncio.Event | None = None

    # --- scanning ---------------------------------------------------------

    def _snapshot(self, root: Path) -> tuple[Snapshot, bool]:
        files: Snapshot = {}
        overflow = False
        if not root.is_dir():
            return files, False
        stack = [root]
        while stack and not overflow:
            current = stack.pop()
            try:
                entries = list(current.iterdir())
            except OSError:
                continue
            for entry in entries:
                name = entry.name
                if name.startswith("."):
                    continue
                try:
                    if entry.is_dir() and not entry.is_symlink():
                        stack.append(entry)
                    elif entry.is_file():
                        if len(files) >= self.max_files:
                            overflow = True
                            break
                        stat = entry.stat()
                        rel = entry.relative_to(root).as_posix()
                        files[rel] = (int(stat.st_size), int(stat.st_mtime_ns))
                except OSError:
                    continue
        return files, overflow

    def _project_ids(self) -> list[str]:
        conn = self.db.connect()
        try:
            rows = conn.execute("SELECT id FROM projects").fetchall()
            return [str(row["id"]) for row in rows]
        finally:
            conn.close()

    def scan_once(self) -> list[dict[str, Any]]:
        emitted: list[dict[str, Any]] = []
        for project_id in self._project_ids():
            root = self.settings.projects_dir / project_id / "workspace"
            snapshot, overflow = self._snapshot(root)
            if project_id not in self._snapshots:
                # First pass is the baseline: existing files are not "new".
                self._snapshots[project_id] = snapshot
                if overflow:
                    self._warn_overflow(project_id, emitted)
                continue
            previous = self._snapshots[project_id]
            self._snapshots[project_id] = snapshot
            if overflow:
                self._warn_overflow(project_id, emitted)

            created = sorted(path for path in snapshot if path not in previous)
            deleted = sorted(path for path in previous if path not in snapshot)
            modified = sorted(
                path
                for path in snapshot
                if path in previous and snapshot[path] != previous[path]
            )
            for path in deleted:
                emitted.append(
                    self.execution.emit(
                        "file.deleted",
                        f"File deleted: {path}",
                        payload={"path": path, "operation": "deleted", "source": "workspace"},
                        project_id=project_id,
                        status="info",
                        source="workspace_watcher",
                    )
                )
            for path in created:
                size = snapshot[path][0]
                emitted.append(
                    self.execution.emit(
                        "file.created",
                        f"File created: {path}",
                        payload={"path": path, "size": size, "operation": "created", "source": "workspace"},
                        project_id=project_id,
                        status="success",
                        source="workspace_watcher",
                    )
                )
            for path in modified:
                size = snapshot[path][0]
                emitted.append(
                    self.execution.emit(
                        "file.modified",
                        f"File modified: {path}",
                        payload={"path": path, "size": size, "operation": "modified", "source": "workspace"},
                        project_id=project_id,
                        status="info",
                        source="workspace_watcher",
                    )
                )
        return emitted

    def _warn_overflow(self, project_id: str, emitted: list[dict[str, Any]]) -> None:
        if project_id in self._warned:
            return
        self._warned.add(project_id)
        emitted.append(
            self.execution.emit(
                "system.warning",
                "Workspace file watch skipped files: folder has too many files",
                payload={"reason": "max_files", "max_files": self.max_files, "source": "workspace"},
                project_id=project_id,
                status="warning",
                source="workspace_watcher",
            )
        )

    # --- background loop --------------------------------------------------

    async def _run(self) -> None:
        assert self._stop is not None
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.interval)
                break
            except asyncio.TimeoutError:
                pass
            try:
                await asyncio.to_thread(self.scan_once)
            except Exception as exc:  # noqa: BLE001 - watcher must stay alive
                print(f"[agenthat] file watcher error: {exc}", file=sys.stderr)

    def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._stop = asyncio.Event()
        self._task = loop.create_task(self._run(), name="agenthat-file-watcher")

    def stop(self) -> None:
        if self._stop is not None:
            self._stop.set()
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
