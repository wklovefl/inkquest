from __future__ import annotations

import hashlib
import json
from typing import Any

from app.llm.base import LLMClient

CACHE_VERSION = "v2"


class CachedLLMClient(LLMClient):
    """Decorator: content-addressed cache for identical requests."""

    provider = "cached"

    def __init__(self, inner: LLMClient, repo: Any) -> None:
        self.inner = inner
        self.repo = repo
        self.model = inner.model
        self.last_cache_hit = False

    async def complete(
        self,
        prompt: str,
        *,
        system: str = "",
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
        seed: int = 7,
        num_ctx: int | None = None,
        keep_alive: str | int | None = None,
    ) -> str:
        raw = json.dumps(
            {
                "v": CACHE_VERSION,
                "provider": self.inner.provider,
                "model": self.inner.model,
                "system": system,
                "prompt": prompt,
                "schema": json_schema,
                "temperature": temperature,
                "seed": seed,
                "num_ctx": num_ctx,
                "num_predict": getattr(self.inner, "num_predict", None),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        key = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        try:
            cached = await self.repo.get(key)
        except Exception:  # noqa: BLE001 - cache must never break generation
            cached = None
        self.last_cache_hit = cached is not None
        if cached is not None:
            return cached
        out = await self.inner.complete(
            prompt,
            system=system,
            json_schema=json_schema,
            temperature=temperature,
            seed=seed,
            num_ctx=num_ctx,
            keep_alive=keep_alive,
        )
        try:
            await self.repo.put(
                key,
                provider=self.inner.provider,
                model=self.inner.model,
                prompt=prompt[:4000],
                response=out,
            )
        except Exception:  # noqa: BLE001 - lost cache write is acceptable
            pass
        return out

    async def aclose(self) -> None:
        await self.inner.aclose()
