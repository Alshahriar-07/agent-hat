"""Provider profile, credential, connection test, model, and assignment service."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import asdict
from typing import Any

import httpx

from ..db import Database
from ..errors import ApiError, not_found, validation_error
from ..providers.base import ConnectionResult, ProviderAdapter, ProviderError
from ..providers.registry import PROVIDER_TYPES, PROVIDER_TYPE_MAP, create_adapter
from ..security.vault import CredentialVault, VaultUnavailable
from ..utils import dumps, loads, new_id, utcnow
from . import audit, settings as settings_svc

ROLES: list[dict[str, str]] = [
    {"role": "main", "label": "Main agent", "description": "Plans tasks, selects tools, and writes summaries."},
    {"role": "researcher", "label": "Researcher", "description": "Bounded research subtasks and data gathering."},
    {"role": "analyst", "label": "Analyst", "description": "Reviews observations and drafts findings."},
    {"role": "reporter", "label": "Reporter", "description": "Turns findings into report text."},
]
ROLE_MAP = {item["role"]: item for item in ROLES}


def _status_for_error(exc: ProviderError) -> int:
    if exc.code in {"missing_credential", "invalid_credential", "model_not_found", "malformed_response", "no_model_configured", "provider_error"}:
        return 400
    if exc.code == "rate_limited":
        return 429
    if exc.code == "credential_vault_unavailable":
        return 503
    return 502


class ProviderService:
    def __init__(
        self,
        db: Database,
        vault: CredentialVault,
        transport: httpx.AsyncBaseTransport | None = None,
        adapter_factory=create_adapter,
    ) -> None:
        self.db = db
        self.vault = vault
        self.transport = transport
        self.adapter_factory = adapter_factory

    # --- profiles ---------------------------------------------------------

    def _profile_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        meta = loads(row["metadata"], {}) or {}
        last_test = meta.get("last_test")
        public_meta = {k: v for k, v in meta.items() if k != "last_test"}
        return {
            "id": row["id"],
            "provider_type": row["provider_type"],
            "display_name": row["display_name"],
            "endpoint": row["endpoint"],
            "has_credential": bool(row["credential_ref"]),
            "last_test_status": last_test.get("code") if isinstance(last_test, dict) else None,
            "last_test": last_test,
            "metadata": public_meta,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _profile_row(self, conn: sqlite3.Connection, profile_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM provider_profiles WHERE id = ?", (profile_id,)).fetchone()
        if row is None:
            raise not_found("Provider profile", profile_id)
        return row

    def types(self) -> list[dict[str, Any]]:
        return list(PROVIDER_TYPES)

    def list_profiles(self, conn: sqlite3.Connection) -> dict[str, Any]:
        rows = conn.execute("SELECT * FROM provider_profiles ORDER BY created_at ASC").fetchall()
        return {
            "profiles": [self._profile_dict(row) for row in rows],
            "types": self.types(),
            "defaults": self.get_defaults(conn),
            "roles": ROLES,
            "assignments": self.get_assignments(conn),
        }

    def create_profile(
        self,
        conn: sqlite3.Connection,
        provider_type: str,
        display_name: str = "",
        endpoint: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = PROVIDER_TYPE_MAP.get(provider_type)
        if meta is None:
            raise validation_error(f"Unknown provider type: {provider_type}")
        resolved_endpoint = (endpoint or meta["default_base_url"] or "").strip().rstrip("/")
        if not resolved_endpoint:
            raise validation_error("An endpoint URL is required for this provider type.")
        if not resolved_endpoint.lower().startswith(("http://", "https://")):
            raise validation_error("Endpoint must start with http:// or https://.")
        name = (display_name or meta["label"]).strip() or meta["label"]
        now = utcnow()
        profile_id = new_id("prv")
        conn.execute(
            "INSERT INTO provider_profiles (id, provider_type, display_name, endpoint, credential_ref, metadata, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, NULL, ?, ?, ?)",
            (profile_id, provider_type, name, resolved_endpoint, dumps(metadata or {}), now, now),
        )
        conn.commit()
        audit.record(conn, "user", "provider.created", "provider_profile", profile_id, metadata={"provider_type": provider_type})
        return self._profile_dict(self._profile_row(conn, profile_id))

    def update_profile(self, conn: sqlite3.Connection, profile_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        row = self._profile_row(conn, profile_id)
        meta = loads(row["metadata"], {}) or {}
        display_name = changes.get("display_name")
        endpoint = changes.get("endpoint")
        new_meta = changes.get("metadata")
        if display_name is not None:
            display_name = str(display_name).strip()
            if not display_name:
                raise validation_error("Display name cannot be empty.")
        if endpoint is not None:
            endpoint = str(endpoint).strip().rstrip("/")
            if not endpoint.lower().startswith(("http://", "https://")):
                raise validation_error("Endpoint must start with http:// or https://.")
        if isinstance(new_meta, dict):
            meta.update(new_meta)
        conn.execute(
            "UPDATE provider_profiles SET display_name = ?, endpoint = ?, metadata = ?, updated_at = ? WHERE id = ?",
            (
                display_name if display_name is not None else row["display_name"],
                endpoint if endpoint is not None else row["endpoint"],
                dumps(meta),
                utcnow(),
                profile_id,
            ),
        )
        conn.commit()
        audit.record(conn, "user", "provider.updated", "provider_profile", profile_id)
        return self._profile_dict(self._profile_row(conn, profile_id))

    def delete_profile(self, conn: sqlite3.Connection, profile_id: str) -> None:
        row = self._profile_row(conn, profile_id)
        if row["credential_ref"]:
            try:
                self.vault.delete(row["credential_ref"])
            except VaultUnavailable:
                pass
        conn.execute(
            "UPDATE agent_model_assignments SET provider_profile_id = NULL, updated_at = ? WHERE provider_profile_id = ?",
            (utcnow(), profile_id),
        )
        defaults = self.get_defaults(conn)
        if defaults["provider_profile_id"] == profile_id:
            settings_svc.set_value(conn, "default_provider_profile_id", "")
            settings_svc.set_value(conn, "default_model", "")
        conn.execute("DELETE FROM provider_profiles WHERE id = ?", (profile_id,))
        conn.commit()
        audit.record(conn, "user", "provider.deleted", "provider_profile", profile_id)

    # --- credentials ------------------------------------------------------

    def set_credential(self, conn: sqlite3.Connection, profile_id: str, api_key: str) -> dict[str, Any]:
        row = self._profile_row(conn, profile_id)
        secret = (api_key or "").strip()
        if not secret:
            raise validation_error("API key cannot be empty.")
        ref = row["credential_ref"] or f"provider:{profile_id}"
        try:
            self.vault.set(ref, secret)
        except VaultUnavailable as exc:
            raise ApiError(503, "credential_vault_unavailable", str(exc)) from exc
        meta = loads(row["metadata"], {}) or {}
        meta.pop("last_test", None)
        conn.execute(
            "UPDATE provider_profiles SET credential_ref = ?, metadata = ?, updated_at = ? WHERE id = ?",
            (ref, dumps(meta), utcnow(), profile_id),
        )
        conn.commit()
        audit.record(conn, "user", "provider.credential_set", "provider_profile", profile_id)
        return {"ok": True, "has_credential": True}

    def delete_credential(self, conn: sqlite3.Connection, profile_id: str) -> dict[str, Any]:
        row = self._profile_row(conn, profile_id)
        if row["credential_ref"]:
            try:
                self.vault.delete(row["credential_ref"])
            except VaultUnavailable as exc:
                raise ApiError(503, "credential_vault_unavailable", str(exc)) from exc
        meta = loads(row["metadata"], {}) or {}
        meta.pop("last_test", None)
        conn.execute(
            "UPDATE provider_profiles SET credential_ref = NULL, metadata = ?, updated_at = ? WHERE id = ?",
            (dumps(meta), utcnow(), profile_id),
        )
        conn.commit()
        audit.record(conn, "user", "provider.credential_deleted", "provider_profile", profile_id)
        return {"ok": True, "has_credential": False}

    def _secret_for_row(self, row: sqlite3.Row) -> str | None:
        if not row["credential_ref"]:
            return None
        try:
            return self.vault.get(row["credential_ref"])
        except VaultUnavailable as exc:
            raise ProviderError("credential_vault_unavailable", str(exc)) from exc

    def adapter_for_profile(self, row: sqlite3.Row) -> ProviderAdapter:
        meta = PROVIDER_TYPE_MAP.get(row["provider_type"]) or {}
        secret = self._secret_for_row(row)
        auth = meta.get("auth", "optional")
        if auth == "api_key" and not secret:
            raise ProviderError("missing_credential", "No API key is saved for this provider.")
        try:
            return self.adapter_factory(
                row["provider_type"],
                row["endpoint"],
                secret,
                loads(row["metadata"], {}) or {},
                transport=self.transport,
            )
        except ValueError as exc:
            raise ProviderError("provider_error", str(exc)) from exc

    def _store_last_test(self, conn: sqlite3.Connection, profile_id: str, result: ConnectionResult) -> None:
        row = self._profile_row(conn, profile_id)
        meta = loads(row["metadata"], {}) or {}
        meta["last_test"] = asdict(result)
        conn.execute(
            "UPDATE provider_profiles SET metadata = ?, updated_at = ? WHERE id = ?",
            (dumps(meta), utcnow(), profile_id),
        )
        conn.commit()

    async def test_connection(self, conn: sqlite3.Connection, profile_id: str) -> dict[str, Any]:
        row = self._profile_row(conn, profile_id)
        started = time.perf_counter()
        try:
            adapter = self.adapter_for_profile(row)
            result = await adapter.test_connection()
        except ProviderError as exc:
            result = ConnectionResult(ok=False, code=exc.code, message=exc.message)
        if result.latency_ms is None:
            result.latency_ms = int((time.perf_counter() - started) * 1000)
        self._store_last_test(conn, profile_id, result)
        audit.record(
            conn,
            "user",
            "provider.tested",
            "provider_profile",
            profile_id,
            decision="allow" if result.ok else "deny",
            metadata={"ok": result.ok, "code": result.code},
        )
        return asdict(result)

    async def list_models(self, conn: sqlite3.Connection, profile_id: str) -> list[dict[str, Any]]:
        row = self._profile_row(conn, profile_id)
        try:
            adapter = self.adapter_for_profile(row)
            models = await adapter.list_models()
        except ProviderError as exc:
            raise ApiError(_status_for_error(exc), exc.code, exc.message) from exc
        return [{"id": model.id, "label": model.label or model.id} for model in models]

    # --- defaults and role assignments -----------------------------------

    def get_defaults(self, conn: sqlite3.Connection) -> dict[str, str]:
        return {
            "provider_profile_id": str(settings_svc.get(conn, "default_provider_profile_id", "") or ""),
            "model": str(settings_svc.get(conn, "default_model", "") or ""),
        }

    def set_defaults(self, conn: sqlite3.Connection, provider_profile_id: str, model: str) -> dict[str, str]:
        provider_profile_id = (provider_profile_id or "").strip()
        model = (model or "").strip()
        if provider_profile_id:
            self._profile_row(conn, provider_profile_id)
        settings_svc.set_value(conn, "default_provider_profile_id", provider_profile_id)
        settings_svc.set_value(conn, "default_model", model)
        audit.record(
            conn,
            "user",
            "provider.defaults_updated",
            "settings",
            "",
            metadata={"provider_profile_id": provider_profile_id, "model": model},
        )
        return self.get_defaults(conn)

    def get_assignments(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = {row["role"]: row for row in conn.execute("SELECT * FROM agent_model_assignments")}
        out: list[dict[str, Any]] = []
        for role in ROLES:
            row = rows.get(role["role"])
            out.append(
                {
                    "role": role["role"],
                    "label": role["label"],
                    "description": role["description"],
                    "provider_profile_id": row["provider_profile_id"] if row else None,
                    "model_id": row["model_id"] if row else "",
                    "settings": loads(row["settings"], {}) if row else {},
                }
            )
        return out

    def set_assignments(self, conn: sqlite3.Connection, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for item in items:
            role = item.get("role")
            if role not in ROLE_MAP:
                raise validation_error(f"Unknown agent role: {role}")
            profile_id = item.get("provider_profile_id") or None
            if profile_id:
                self._profile_row(conn, profile_id)
            conn.execute(
                "INSERT INTO agent_model_assignments (role, provider_profile_id, model_id, settings, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(role) DO UPDATE SET "
                "provider_profile_id = excluded.provider_profile_id, model_id = excluded.model_id, "
                "settings = excluded.settings, updated_at = excluded.updated_at",
                (role, profile_id, str(item.get("model_id") or "").strip(), dumps(item.get("settings") or {}), utcnow()),
            )
        conn.commit()
        audit.record(conn, "user", "provider.assignments_updated", "settings", "", metadata={"roles": [i.get("role") for i in items]})
        return self.get_assignments(conn)

    def resolve_role(self, conn: sqlite3.Connection, role: str = "main") -> dict[str, Any]:
        """Pick provider profile, model, and parameters for an agent role."""
        row = conn.execute("SELECT * FROM agent_model_assignments WHERE role = ?", (role,)).fetchone()
        defaults = self.get_defaults(conn)
        profile_id = (row["provider_profile_id"] if row is not None and row["provider_profile_id"] else defaults["provider_profile_id"])
        model = (row["model_id"] if row is not None and row["model_id"] else defaults["model"])
        params = loads(row["settings"], {}) if row is not None else {}
        if not profile_id or not model:
            if role == "main" or row is None:
                raise ProviderError(
                    "no_model_configured",
                    "No provider and model are configured. Add a provider profile and set a default model on the Providers page.",
                )
        if not profile_id or not model:
            profile_id = defaults["provider_profile_id"]
            model = defaults["model"]
        if not profile_id or not model:
            raise ProviderError(
                "no_model_configured",
                "No provider and model are configured. Add a provider profile and set a default model on the Providers page.",
            )
        profile_row = conn.execute("SELECT * FROM provider_profiles WHERE id = ?", (profile_id,)).fetchone()
        if profile_row is None:
            raise ProviderError("no_model_configured", "The assigned provider profile no longer exists.")
        return {"profile": profile_row, "model": model, "params": params or {}}

    def resolve_role_or_default(self, conn: sqlite3.Connection, role: str) -> dict[str, Any]:
        """Resolve a specialist role, falling back to the main/default model."""
        row = conn.execute("SELECT * FROM agent_model_assignments WHERE role = ?", (role,)).fetchone()
        if row is not None and row["provider_profile_id"] and row["model_id"]:
            profile_row = conn.execute(
                "SELECT * FROM provider_profiles WHERE id = ?", (row["provider_profile_id"],)
            ).fetchone()
            if profile_row is not None:
                return {"profile": profile_row, "model": row["model_id"], "params": loads(row["settings"], {}) or {}}
        return self.resolve_role(conn, "main")
