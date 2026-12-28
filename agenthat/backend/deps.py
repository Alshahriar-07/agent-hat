"""FastAPI dependency helpers shared by routers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from fastapi import Request

from .config import Settings
from .db import Database


@contextmanager
def db_session(request: Request) -> Iterator[sqlite3.Connection]:
    db: Database = request.app.state.db
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


def settings_of(request: Request) -> Settings:
    return request.app.state.settings
