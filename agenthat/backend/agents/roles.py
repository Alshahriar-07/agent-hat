"""Agent role resolution helpers."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..services.providers import ProviderService

ROLE_NAMES = ("main", "researcher", "analyst", "reporter")


def resolve(providers: ProviderService, conn: sqlite3.Connection, role: str = "main") -> dict[str, Any]:
    """Resolve the provider/model/params for a role, falling back to the main agent."""
    if role == "main":
        return providers.resolve_role(conn, "main")
    return providers.resolve_role_or_default(conn, role)
