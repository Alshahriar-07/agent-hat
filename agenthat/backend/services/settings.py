"""Key-value application settings with an editable-key allowlist."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..errors import ApiError
from ..utils import dumps, loads, utcnow

READ_ONLY_KEYS = {
    "security.approval_mode",
    "security.scope_enforcement",
    "security.policy_version",
}

EDITABLE_PREFIXES = (
    "general.",
    "workspace.",
    "privacy.",
    "notifications.",
    "storage.",
    "default_provider_profile_id",
    "default_model",
    "agent.",
    "ui.",
)

DEFAULTS: dict[str, Any] = {
    "general.theme": "graphite",
    "general.density": "compact",
    "general.confirm_destructive": True,
    "workspace.default_shell": "powershell",
    "privacy.telemetry": False,
    "privacy.redact_logs": True,
    "security.approval_mode": "standard",
    "security.scope_enforcement": "backend",
    "security.policy_version": 1,
    "default_provider_profile_id": "",
    "default_model": "",
}


def is_editable(key: str) -> bool:
    if key in READ_ONLY_KEYS:
        return False
    return any(key == prefix or key.startswith(prefix) if prefix.endswith(".") else key == prefix for prefix in EDITABLE_PREFIXES)


def get_all(conn: sqlite3.Connection) -> dict[str, Any]:
    merged = dict(DEFAULTS)
    for row in conn.execute("SELECT key, value FROM settings"):
        merged[row["key"]] = loads(row["value"], row["value"])
    return merged


def get(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return DEFAULTS.get(key, default)
    return loads(row["value"], default)


def set_value(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, dumps(value)),
    )
    conn.commit()


def update_many(conn: sqlite3.Connection, values: dict[str, Any]) -> dict[str, Any]:
    blocked = [key for key in values if not is_editable(str(key))]
    if blocked:
        raise ApiError(
            403,
            "read_only_setting",
            "These settings cannot be changed: " + ", ".join(sorted(str(k) for k in blocked)),
            {"keys": blocked},
        )
    for key, value in values.items():
        set_value(conn, str(key), value)
    return get_all(conn)
