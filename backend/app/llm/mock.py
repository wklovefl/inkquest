from __future__ import annotations

from typing import Any

from app.llm.base import LLMClient


class MockClient(LLMClient):
    """Offline engine used by CI and by the 'no model installed' demo path.

    The compiler and NPC agent detect ``provider == 'mock'`` and use
    deterministic rule-based generation instead of a real model.
    """

    provider = "mock"

    def __init__(self, model: str = "mock") -> None:
        self.model = model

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
        if json_schema is not None:
            return '{"characters": [], "clues": [], "beats": []}'
        return "……（离线演示模式）我听见了，但此刻不便多说。"
