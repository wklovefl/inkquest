from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import LLMError
from app.llm.base import LLMClient


class OpenAICompatClient(LLMClient):
    """Works with OpenAI, DeepSeek, Qwen(DashScope compatible), Moonshot, etc."""

    provider = "openai"

    def __init__(self, *, model: str, base_url: str, api_key: str, timeout: float = 180.0) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        local = "127.0.0.1" in base_url or "localhost" in base_url
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout), trust_env=not local)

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
            "temperature": temperature,
            "seed": seed,
        }
        if json_schema is not None:
            payload["response_format"] = {"type": "json_object"}
            messages[-1]["content"] = prompt + "\n\n只输出 JSON，不要解释。"
        try:
            r = await self._client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
        except httpx.HTTPError as exc:
            raise LLMError(f"无法连接云端模型：{exc}") from exc
        if r.status_code >= 400:
            raise LLMError(f"云端模型返回 {r.status_code}：{r.text[:300]}")
        data = r.json()
        return data["choices"][0]["message"]["content"]

    async def aclose(self) -> None:
        await self._client.aclose()
