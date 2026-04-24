"""Database layer — SQLite via aiosqlite.

Exports `get_db()` as a FastAPI dependency; on first access, creates the DB file and
applies `schema.sql` (idempotent — uses IF NOT EXISTS throughout).
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite

from backend.app.config import settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
_DB_PATH = Path(settings.VECTOR_DB_PATH).parent / "app.db"
_init_lock = asyncio.Lock()
_initialised = False


async def _ensure_initialised() -> None:
    global _initialised
    if _initialised:
        return
    async with _init_lock:
        if _initialised:
            return
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        async with aiosqlite.connect(_DB_PATH) as db:
            await db.executescript(schema)
            await db.commit()
        _initialised = True


@asynccontextmanager
async def connection():
    """Async context manager yielding an aiosqlite connection with row factory set."""
    await _ensure_initialised()
    async with aiosqlite.connect(_DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        yield db


async def get_db():
    """FastAPI dependency form."""
    async with connection() as db:
        yield db


def db_path() -> Path:
    return _DB_PATH
