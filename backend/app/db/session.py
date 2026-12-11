from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.base import Base

_engine: Any = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def configure_database(url: str | None = None) -> None:
    """(Re)create the engine. Used by app startup and tests."""
    global _engine, _session_factory
    db_url = url or settings.database_url
    kwargs: dict[str, object] = {}
    if db_url.startswith("sqlite"):
        # concurrent writers: background compile + cache repo from another session
        kwargs["connect_args"] = {"timeout": 30}
    _engine = create_async_engine(db_url, echo=False, future=True, **kwargs)
    if db_url.startswith("sqlite"):
        from sqlalchemy import event

        @event.listens_for(_engine.sync_engine, "connect")
        def _sqlite_pragmas(dbapi_connection: object, _: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)


def get_engine() -> Any:
    if _engine is None:
        configure_database()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        configure_database()
    assert _session_factory is not None
    return _session_factory


async def init_db() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    if _engine is not None:
        await _engine.dispose()


async def get_db() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session
