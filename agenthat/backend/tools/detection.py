"""Read-only detection of external command line tools."""

from __future__ import annotations

import shutil
import subprocess
from typing import Any


def detect_tool(binary: str, version_args: tuple[str, ...] = ("--version",)) -> dict[str, Any]:
    path = shutil.which(binary)
    if not path:
        return {"installed": False, "path": None, "version": None}
    version: str | None = None
    try:
        proc = subprocess.run(
            [path, *version_args],
            capture_output=True,
            text=True,
            timeout=6,
            shell=False,
        )
        output = (proc.stdout or proc.stderr or "").strip()
        if output:
            version = output.splitlines()[0].strip()[:140]
    except (OSError, subprocess.SubprocessError):
        version = None
    return {"installed": True, "path": path, "version": version}


def detect_external_tools(binaries: list[str]) -> dict[str, dict[str, Any]]:
    return {binary: detect_tool(binary) for binary in binaries}
