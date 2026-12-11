from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import LLMCache
from app.db.session import get_session_factory


class LLMCacheRepo:
    def __init__(self, factory: async_sessionmaker[AsyncSession] | None = None) -> None:
        self._factory = factory

    def _session(self) -> AsyncSession:
        return (self._factory or get_session_factory())()

    async def get(self, key: str) -> str | None:
        async with self._session() as session:
            row = await session.get(LLMCache, key)
            if row is None:
                return None
            row.hits += 1
            await session.commit()
            return row.response

    async def put(self, key: str, *, provider: str, model: str, prompt: str, response: str) -> None:
        async with self._session() as session:
            if await session.get(LLMCache, key) is None:
                session.add(
                    LLMCache(key=key, provider=provider, model=model, prompt=prompt, response=response)
                )
                await session.commit()
