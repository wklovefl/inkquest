from __future__ import annotations

from typing import Literal

from app.core.config import LLMSpec, settings
from app.llm.base import LLMClient
from app.llm.cached import CachedLLMClient
from app.llm.mock import MockClient
from app.llm.ollama import OllamaClient
from app.llm.openai_compat import OpenAICompatClient

Role = Literal["compile", "npc"]


def build_client(spec: LLMSpec, role: Role, cache_repo: object | None = None) -> LLMClient:
    """Two-level factory: compile role (quality) vs npc role (latency)."""
    if spec.provider == "mock":
        return MockClient()
    if spec.provider == "openai":
        client: LLMClient = OpenAICompatClient(
            model=spec.compile_model if role == "compile" else spec.npc_model,
            base_url=spec.base_url,
            api_key=spec.api_key,
            timeout=settings.llm_timeout,
        )
    else:
        # compile is a batch job: keep the model warm for 10 min to avoid
        # reloading 2.5GB between chunks; chat releases VRAM immediately.
        keep_alive = "10m" if role == "compile" else spec.keep_alive
        client = OllamaClient(
            model=spec.compile_model if role == "compile" else spec.npc_model,
            base_url=spec.base_url,
            think=spec.think,
            keep_alive=keep_alive,
            num_ctx=spec.compile_num_ctx if role == "compile" else spec.npc_num_ctx,
            timeout=settings.llm_timeout,
            num_predict=1400 if role == "compile" else 200,
        )
    if settings.cache_enabled and cache_repo is not None:
        return CachedLLMClient(client, cache_repo)
    return client


def current_spec():  # convenience for API/health
    return settings.resolve_llm()
