from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LLMClient(ABC):
    provider: str = "base"
    model: str = "base"

    @abstractmethod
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
        """Return raw model text. Callers validate JSON themselves."""

    async def aclose(self) -> None:  # pragma: no cover - optional cleanup
        return None
