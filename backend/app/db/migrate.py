"""Idempotent lightweight migrations (add missing columns only)."""
from __future__ import annotations

from sqlalchemy import inspect, text

from app.core.logging import get_logger

log = get_logger(__name__)

# table, column, DDL type
ALTERS: list[tuple[str, str, str]] = [
    ("books", "briefing", "JSON"),
    ("acts", "scene", "VARCHAR(30)"),
    ("acts", "time_of_day", "VARCHAR(20)"),
    ("characters", "appearance", "TEXT"),
    ("dialogue_turns", "act_idx", "INTEGER"),
]


async def ensure_columns(engine) -> None:
    async with engine.begin() as conn:
        def _run(sync_conn) -> None:
            insp = inspect(sync_conn)
            tables = set(insp.get_table_names())
            for table, column, ddl in ALTERS:
                if table not in tables:
                    continue
                cols = {c["name"] for c in insp.get_columns(table)}
                if column in cols:
                    continue
                sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
                log.info("migrated: %s.%s added", table, column)

        await conn.run_sync(_run)