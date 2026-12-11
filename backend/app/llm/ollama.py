from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import LLMError
from app.core.logging import get_logger
from app.llm.base import LLMClient

log = get_logger(__name__)


class OllamaClient(LLMClient):
    provider = "ollama"

    def __init__(
        self,
        *,
        model: str,
        base_url: str,
        think: bool = False,
        keep_alive: str | int | None = 0,
        num_ctx: int = 4096,
        timeout: float = 180.0,
        num_predict: int = 512,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.think = think
        self.keep_alive = keep_alive
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        # localhost must bypass the Windows/system proxy (VPN tools often set one)
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout), trust_env=False)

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
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "seed": seed,
                "num_ctx": num_ctx or self.num_ctx,
                "num_predict": self.num_predict,
                # small/medium models sometimes loop in JSON mode; keep it bounded
                "repeat_penalty": 1.08,
                "repeat_last_n": 128,
            },
        }
        # Qwen3 style hybrid models: disable chain-of-thought for latency
        if self.think is not None:
            payload["think"] = self.think
        ka = self.keep_alive if keep_alive is None else keep_alive
        if ka is not None:
            payload["keep_alive"] = ka
        if json_schema is not None:
            payload["format"] = json_schema

        try:
            r = await self._client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"无法连接本地 Ollama（{self.base_url}）：{exc}") from exc
        if r.status_code >= 400:
            raise LLMError(f"Ollama 返回 {r.status_code}：{r.text[:300]}")
        data = r.json()
        content = (data.get("message") or {}).get("content", "")
        if not content:
            raise LLMError("Ollama 返回空内容")
        return content

    async def unload(self) -> None:
        """Ask Ollama to release VRAM immediately."""
        try:
            await self._client.post(
                f"{self.base_url}/api/generate",
                json={"model": self.model, "keep_alive": 0, "prompt": ""},
            )
        except httpx.HTTPError as exc:  # pragma: no cover
            log.warning("unload failed: %s", exc)

    async def aclose(self) -> None:
        await self._client.aclose()
