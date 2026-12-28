"""Development launcher: starts the backend, then the Tauri dev window."""

from __future__ import annotations

import os
import secrets
import shutil
import sys
import threading
import time
from pathlib import Path

import httpx

from .ports import PortUnavailable, find_free_port, is_port_free
from .preflight import repo_root, run_preflight, rust_bin_dir
from .process import CommandTree

VITE_PORT = 1420
DEFAULT_BACKEND_PORT = 8756
HEALTH_TIMEOUT = 25.0


def backend_command(port: int) -> list[str]:
    """Backend argv. The API token is never part of this list."""
    return [sys.executable, "-m", "agenthat.backend", "--host", "127.0.0.1", "--port", str(port)]


def backend_env(port: int, token: str) -> dict[str, str]:
    env = dict(os.environ)
    env["AGENTHAT_API_TOKEN"] = token
    env["AGENTHAT_DEV"] = "1"
    env["AGENTHAT_PORT"] = str(port)
    return env


def npm_command(which=shutil.which) -> list[str]:
    """Return a command that runs npm without depending on shell=True."""
    npm = which("npm") or which("npm.cmd") or "npm"
    path = Path(npm)
    if path.suffix.lower() in {".cmd", ".bat"}:
        node = which("node") or "node"
        cli = path.parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
        if cli.exists():
            return [node, str(cli)]
        comspec = os.environ.get("COMSPEC", "cmd.exe")
        return [comspec, "/d", "/c", npm]
    return [npm]


def tauri_env(port: int, token: str) -> dict[str, str]:
    env = dict(os.environ)
    bin_dir = rust_bin_dir()
    if bin_dir.exists():
        existing = env.get("PATH", "")
        env["PATH"] = f"{bin_dir}{os.pathsep}{existing}" if existing else str(bin_dir)
    env["AGENTHAT_BACKEND_URL"] = f"http://127.0.0.1:{port}"
    env["AGENTHAT_API_TOKEN"] = token
    env["AGENTHAT_DEV"] = "1"
    env["AGENTHAT_PYTHON"] = sys.executable
    return env


def wait_for_health(port: int, proc: CommandTree | None = None, timeout: float = HEALTH_TIMEOUT) -> bool:
    deadline = time.monotonic() + timeout
    url = f"http://127.0.0.1:{port}/health"
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            response = httpx.get(url, timeout=1.0)
            if response.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    return False


def request_backend_shutdown(port: int, token: str, timeout: float = 3.0) -> bool:
    try:
        response = httpx.post(
            f"http://127.0.0.1:{port}/api/system/shutdown",
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
        )
        return response.status_code == 200
    except httpx.HTTPError:
        return False


class BackendSupervisor:
    """Owns the backend child process and restarts it with bounded backoff."""

    def __init__(
        self,
        root: Path,
        port: int,
        token: str,
        max_restarts: int = 3,
        backoff: tuple[float, ...] = (1.0, 2.0, 5.0),
        echo: bool = True,
    ) -> None:
        self.root = root
        self.port = port
        self.token = token
        self.max_restarts = max_restarts
        self.backoff = backoff
        self.echo = echo
        self.current: CommandTree | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._restarts = 0

    def _launch(self) -> CommandTree:
        tree = CommandTree("backend", backend_command(self.port), cwd=self.root, env=backend_env(self.port, self.token))
        tree.start()
        if self.echo:
            tree.pump(lambda line: print(f"[backend] {line}", flush=True))
        self.current = tree
        return tree

    def start(self) -> None:
        self._launch()
        self._thread = threading.Thread(target=self._watch, name="backend-supervisor", daemon=True)
        self._thread.start()

    def _log(self, message: str) -> None:
        print(f"[agenthat] {message}", flush=True)

    def _watch(self) -> None:
        while not self._stop.is_set():
            proc = self.current
            if proc is not None and proc.poll() is not None and not self._stop.is_set():
                if self._restarts >= self.max_restarts:
                    self._log(f"Backend exited (code {proc.poll()}) and restart limit reached.")
                    return
                delay = self.backoff[min(self._restarts, len(self.backoff) - 1)]
                self._log(f"Backend exited (code {proc.poll()}). Restarting in {delay:.0f}s...")
                if self._stop.wait(delay):
                    return
                try:
                    tree = self._launch()
                    self._restarts += 1
                    if wait_for_health(self.port, tree, timeout=10.0):
                        self._log("Backend restarted.")
                    else:
                        self._log("Backend restarted but is not healthy yet.")
                except OSError as exc:
                    self._log(f"Could not restart backend: {exc}")
            self._stop.wait(0.4)

    def stop_backend(self) -> None:
        proc = self.current
        if proc is None or proc.poll() is not None:
            return
        request_backend_shutdown(self.port, self.token, timeout=2.0)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return
            time.sleep(0.1)
        proc.terminate()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.stop_backend()


def print_preflight(results) -> None:
    for check in results:
        mark = "OK  " if check.ok else "FAIL"
        print(f"[preflight] {mark} {check.name}: {check.detail}", flush=True)
        if not check.ok and check.fix:
            print(f"           fix: {check.fix}", flush=True)


def run(port: int | None = None, no_launch: bool = False) -> int:
    root = repo_root()
    frontend = root / "frontend"

    results = run_preflight(root, skip_ports=no_launch)
    print_preflight(results)
    if any(not c.ok for c in results):
        print("[agenthat] Environment is not ready. Fix the failed checks and run again.", flush=True)
        return 1

    try:
        backend_port = find_free_port(port or DEFAULT_BACKEND_PORT)
    except PortUnavailable as exc:
        print(f"[agenthat] {exc}", flush=True)
        return 1

    if not no_launch and not is_port_free(VITE_PORT):
        print(f"[agenthat] Port {VITE_PORT} is in use. Close the other process and try again.", flush=True)
        return 1

    token = secrets.token_urlsafe(32)
    supervisor = BackendSupervisor(root, backend_port, token)
    supervisor.start()
    print(f"[agenthat] Backend starting on http://127.0.0.1:{backend_port}", flush=True)

    if not wait_for_health(backend_port, supervisor.current, timeout=HEALTH_TIMEOUT):
        print("[agenthat] Backend did not become ready in time.", flush=True)
        supervisor.stop()
        return 1
    print("[agenthat] Backend ready.", flush=True)

    if no_launch:
        print("[agenthat] --no-launch is set. Backend runs until Ctrl+C.", flush=True)
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            supervisor.stop()
        return 0

    tauri = CommandTree(
        "tauri",
        [*npm_command(), "run", "tauri", "dev"],
        cwd=frontend,
        env=tauri_env(backend_port, token),
    )
    try:
        tauri.start()
    except OSError as exc:
        print(f"[agenthat] Could not start Tauri dev: {exc}", flush=True)
        supervisor.stop()
        return 1
    tauri.pump(lambda line: print(f"[tauri] {line}", flush=True))
    print("[agenthat] Opening AgentHat desktop window...", flush=True)

    exit_code = 0
    try:
        exit_code = tauri.wait()
    except KeyboardInterrupt:
        print("\n[agenthat] Interrupted. Shutting down...", flush=True)
        exit_code = 0
    finally:
        tauri.terminate()
        supervisor.stop()
    print(f"[agenthat] Stopped (exit code {exit_code}).", flush=True)
    return exit_code
