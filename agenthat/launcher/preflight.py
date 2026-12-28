"""Environment checks run before launching the desktop app."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .ports import is_port_free


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""
    fix: str = ""


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def rust_bin_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".cargo" / "bin"


def _find_executable(name: str, which=shutil.which) -> str | None:
    found = which(name)
    if found:
        return found
    for candidate in (rust_bin_dir() / name, rust_bin_dir() / f"{name}.exe"):
        if candidate.exists():
            return str(candidate)
    return None


def _vswhere_path() -> Path:
    program_files = os.environ.get("ProgramFiles(x86)") or "C:/Program Files (x86)"
    return Path(program_files) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"


def _check_msvc() -> CheckResult:
    vswhere = _vswhere_path()
    if not vswhere.exists():
        return CheckResult(
            "msvc",
            False,
            "Visual Studio Build Tools not found",
            'winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --override '
            '"--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"',
        )
    try:
        proc = subprocess.run(
            [
                str(vswhere),
                "-latest",
                "-products",
                "*",
                "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                "-property",
                "installationPath",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return CheckResult("msvc", False, f"vswhere failed: {exc}", "Reinstall Visual Studio Build Tools.")
    path = proc.stdout.strip()
    if proc.returncode == 0 and path:
        return CheckResult("msvc", True, path)
    return CheckResult(
        "msvc",
        False,
        "C++ build tools workload not installed",
        "Open Visual Studio Installer for Build Tools and add 'Desktop development with C++'.",
    )


def _check_rust(which=shutil.which) -> CheckResult:
    rustc = _find_executable("rustc", which)
    if not rustc:
        return CheckResult(
            "rust",
            False,
            "rustc not found",
            "Install Rust with winget install --id Rustlang.Rustup --exact",
        )
    try:
        proc = subprocess.run([rustc, "-vV"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return CheckResult("rust", False, f"rustc failed: {exc}", "Reinstall Rust.")
    host_line = next((line for line in proc.stdout.splitlines() if line.startswith("host:")), "")
    host = host_line.split(":", 1)[1].strip() if ":" in host_line else ""
    if "msvc" not in host:
        return CheckResult(
            "rust",
            False,
            f"Active Rust host is {host or 'unknown'}; Tauri 2 needs the MSVC toolchain",
            "rustup toolchain install stable-x86_64-pc-windows-msvc && rustup default stable-x86_64-pc-windows-msvc",
        )
    return CheckResult("rust", True, f"{rustc} ({host})")


def _check_webview2() -> CheckResult:
    roots = [
        Path(os.environ.get("ProgramFiles(x86)") or "C:/Program Files (x86)") / "Microsoft" / "EdgeWebView" / "Application",
        Path(os.environ.get("ProgramFiles") or "C:/Program Files") / "Microsoft" / "EdgeWebView" / "Application",
    ]
    for root in roots:
        if root.exists() and any(root.iterdir()):
            return CheckResult("webview2", True, str(root))
    return CheckResult(
        "webview2",
        False,
        "Microsoft Edge WebView2 Runtime not found",
        "Install the Evergreen WebView2 Runtime from https://developer.microsoft.com/microsoft-edge/webview2/",
    )


def _check_module(module: str) -> CheckResult:
    if importlib.util.find_spec(module) is not None:
        return CheckResult(f"python:{module}", True, "installed")
    return CheckResult(
        f"python:{module}",
        False,
        f"Python package '{module}' is not installed",
        f'"{sys.executable}" -m pip install -r requirements.txt',
    )


def run_preflight(
    root: Path | None = None,
    which=shutil.which,
    skip_ports: bool = False,
    check_webkit: bool = True,
) -> list[CheckResult]:
    root = root or repo_root()
    frontend = root / "frontend"
    results: list[CheckResult] = []

    for module in ("fastapi", "uvicorn", "pydantic", "httpx", "keyring", "fpdf2"):
        results.append(_check_module(module))

    node = which("node")
    results.append(
        CheckResult("node", bool(node), node or "not found", "Install Node.js 20 or newer from https://nodejs.org")
        if not node
        else CheckResult("node", True, node)
    )
    npm = which("npm")
    results.append(
        CheckResult("npm", True, npm) if npm else CheckResult("npm", False, "not found", "Install Node.js (includes npm).")
    )

    results.append(_check_rust(which))
    results.append(_check_msvc())
    if check_webkit:
        results.append(_check_webview2())

    results.append(
        CheckResult("frontend", (frontend / "package.json").exists(), str(frontend), "frontend/package.json is missing.")
    )
    node_modules = frontend / "node_modules"
    results.append(
        CheckResult(
            "frontend-deps",
            node_modules.exists(),
            str(node_modules),
            f'cd frontend && "{npm or "npm"}" install',
        )
    )
    tauri_cli = node_modules / "@tauri-apps" / "cli"
    results.append(
        CheckResult(
            "tauri-cli",
            tauri_cli.exists(),
            str(tauri_cli),
            f'cd frontend && "{npm or "npm"}" install',
        )
    )
    results.append(
        CheckResult(
            "src-tauri",
            (frontend / "src-tauri" / "tauri.conf.json").exists(),
            str(frontend / "src-tauri"),
            "frontend/src-tauri is missing.",
        )
    )
    if not skip_ports:
        results.append(
            CheckResult(
                "vite-port",
                is_port_free(1420),
                "port 1420 is free" if is_port_free(1420) else "port 1420 is in use",
                "Close the process using port 1420 and try again.",
            )
        )
    return results
