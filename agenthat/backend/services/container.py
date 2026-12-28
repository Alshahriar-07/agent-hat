"""Service container: builds and tears down application services."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import FastAPI

from ..agents.orchestrator import AgentService
from ..config import Settings
from ..db import Database
from ..security.vault import CredentialVault, get_vault
from .broker import ToolBroker
from .execution_events import ExecutionEventService
from .files import ProjectFileWatcher
from .providers import ProviderService
from .terminal import TerminalService


@dataclass
class Services:
    db: Database
    settings: Settings
    vault: CredentialVault
    providers: ProviderService
    broker: ToolBroker
    agent: AgentService
    terminal: TerminalService
    execution: ExecutionEventService
    watcher: ProjectFileWatcher | None = None
    shutdown_hooks: list[Callable[[], Any]] = field(default_factory=list)


def init_services(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    db: Database = app.state.db
    vault = get_vault()
    execution = ExecutionEventService(db)
    providers = ProviderService(db, vault)
    broker = ToolBroker(db, settings, execution=execution)
    agent = AgentService(db, settings, providers, broker, execution=execution)
    agent.recover_interrupted()
    terminal = TerminalService(settings, execution=execution)
    watcher = ProjectFileWatcher(db, settings, execution)
    watcher.start()
    app.state.services = Services(
        db=db,
        settings=settings,
        vault=vault,
        providers=providers,
        broker=broker,
        agent=agent,
        terminal=terminal,
        execution=execution,
        watcher=watcher,
        shutdown_hooks=[agent.shutdown, terminal.close_all, watcher.stop],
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
