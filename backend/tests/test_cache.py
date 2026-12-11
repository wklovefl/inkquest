from typing import Any

from app.llm.base import LLMClient
from app.llm.cached import CachedLLMClient


class FakeRepo:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.gets = 0

    async def get(self, key: str) -> str | None:
        self.gets += 1
        return self.data.get(key)

    async def put(self, key: str, *, provider: str, model: str, prompt: str, response: str) -> None:
        self.data[key] = response


class FakeLLM(LLMClient):
    provider = "fake"
    model = "fake-1"

    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, prompt: str, **kw: Any) -> str:
        self.calls += 1
        return f"reply-{self.calls}"


async def test_same_prompt_hits_cache():
    inner = FakeLLM()
    cached = CachedLLMClient(inner, FakeRepo())
    first = await cached.complete("你好")
    second = await cached.complete("你好")
    assert first == second == "reply-1"
    assert inner.calls == 1
    assert cached.last_cache_hit is True


async def test_different_prompt_misses_cache():
    inner = FakeLLM()
    cached = CachedLLMClient(inner, FakeRepo())
    await cached.complete("你好")
    out = await cached.complete("再见")
    assert out == "reply-2"
    assert inner.calls == 2


class BrokenRepo:
    async def get(self, key: str) -> str | None:
        raise RuntimeError("database is locked")

    async def put(self, key: str, **kw: Any) -> None:
        raise RuntimeError("database is locked")


async def test_cache_failure_never_breaks_generation():
    inner = FakeLLM()
    cached = CachedLLMClient(inner, BrokenRepo())
    assert await cached.complete("你好") == "reply-1"
    assert inner.calls == 1
    assert cached.last_cache_hit is False


async def test_schema_and_temperature_are_part_of_key():
    inner = FakeLLM()
    cached = CachedLLMClient(inner, FakeRepo())
    await cached.complete("你好", temperature=0.1)
    await cached.complete("你好", temperature=0.9)
    assert inner.calls == 2
