"""Service container: builds and tears down application services."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import FastAPI

from ..config import Settings
from ..db import Database
from ..security.vault import CredentialVault, get_vault
from .providers import ProviderService


@dataclass
class Services:
    db: Database
    settings: Settings
    vault: CredentialVault
    providers: ProviderService
    shutdown_hooks: list[Callable[[], Any]] = field(default_factory=list)


def init_services(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    db: Database = app.state.db
    vault = get_vault()
    providers = ProviderService(db, vault)
    app.state.services = Services(
        db=db,
        settings=settings,
        vault=vault,
        providers=providers,
        shutdown_hooks=[],
    )


def shutdown_services(app: FastAPI) -> None:
    services = getattr(app.state, "services", None)
    if services is None:
        return
    for hook in list(services.shutdown_hooks):
        try:
            hook()
        except Exception:
            pass
