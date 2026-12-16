from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

os.environ["LLM_PROFILE"] = "mock"
_TMP = Path(tempfile.gettempdir()) / "inkquest_test.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP.as_posix()}"
os.environ["SEED_DIR"] = str(BACKEND / "data" / "seed")

import httpx  # noqa: E402


@pytest.fixture()
async def db_session():
    from app.db import models  # noqa: F401 - register tables before create_all
    from app.db.session import configure_database, dispose_db, get_session_factory, init_db

    if _TMP.exists():
        _TMP.unlink()
    configure_database(os.environ["DATABASE_URL"])
    await init_db()
    from app.db.seed import load_seeds

    async with get_session_factory()() as session:
        await load_seeds(session)
    yield get_session_factory()
    await dispose_db()


@pytest.fixture()
async def client(db_session) -> AsyncIterator[httpx.AsyncClient]:
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
