"""Safe path handling for project workspace files."""

from __future__ import annotations

from pathlib import Path


class PathTraversalError(ValueError):
    """Raised when a path would escape its base folder."""


def safe_filename(name: str) -> str:
    """Reduce a user-supplied name to a safe single filename component."""
    raw = (name or "").replace("\\", "/")
    candidate = raw.split("/")[-1].strip()
    candidate = "".join(ch for ch in candidate if ch.isprintable() and ch not in '<>:"|?*')
    candidate = candidate.strip(". ")
    if not candidate or candidate in {".", ".."}:
        candidate = "file"
    if len(candidate) > 120:
        stem = Path(candidate).stem[:100]
        suffix = Path(candidate).suffix[:19]
        candidate = f"{stem}{suffix}"
    return candidate


def safe_join(base: Path, *parts: str) -> Path:
    """Join path parts under ``base`` and refuse anything that resolves outside it."""
    base_resolved = Path(base).resolve()
    candidate = base_resolved.joinpath(*[str(p) for p in parts]).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError as exc:
        raise PathTraversalError(f"Path escapes base directory: {candidate}") from exc
    return candidate
