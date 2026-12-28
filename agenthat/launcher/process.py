"""Child process management with output streaming and tree termination."""

from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path
from typing import Callable, Mapping, Sequence


def _creation_flags() -> int:
    if os.name == "nt":
        return getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return 0


class CommandTree:
    """A child command plus its descendants, terminable on Windows and POSIX."""

    def __init__(
        self,
        name: str,
        args: Sequence[str],
        cwd: Path,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self.name = name
        self.args = list(args)
        self.cwd = Path(cwd)
        self.env = dict(env) if env is not None else None
        self.proc: subprocess.Popen | None = None
        self._readers: list[threading.Thread] = []

    def start(self) -> None:
        kwargs: dict = {
            "cwd": str(self.cwd),
            "env": self.env,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "bufsize": 1,
        }
        if os.name == "nt":
            kwargs["creationflags"] = _creation_flags()
        else:
            kwargs["start_new_session"] = True
        self.proc = subprocess.Popen(self.args, **kwargs)

    @property
    def pid(self) -> int | None:
        return self.proc.pid if self.proc is not None else None

    def pump(self, on_line: Callable[[str], None]) -> None:
        """Read combined output lines on a background thread and pass them to ``on_line``."""

        def _reader() -> None:
            assert self.proc is not None and self.proc.stdout is not None
            for raw in self.proc.stdout:
                line = raw.rstrip("\r\n")
                try:
                    on_line(line)
                except Exception:
                    pass

        thread = threading.Thread(target=_reader, name=f"{self.name}-output", daemon=True)
        thread.start()
        self._readers.append(thread)

    def poll(self) -> int | None:
        return self.proc.poll() if self.proc is not None else None

    def wait(self, timeout: float | None = None) -> int:
        if self.proc is None:
            return 0
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return 1

    def terminate(self, timeout: float = 5.0) -> None:
        if self.proc is None or self.proc.poll() is not None:
            return
        pid = self.proc.pid
        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    capture_output=True,
                    timeout=20,
                )
            except (OSError, subprocess.SubprocessError):
                try:
                    self.proc.kill()
                except OSError:
                    pass
        else:
            try:
                os.killpg(os.getpgid(pid), 15)
            except OSError:
                try:
                    self.proc.terminate()
                except OSError:
                    pass
            try:
                self.proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(pid), 9)
                except OSError:
                    self.proc.kill()
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pass
