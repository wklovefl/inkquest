"""Application settings and LLM profile resolution.

The project is school-assignment compliant by default (local Ollama / mock),
but the same code powers a product build by switching ``LLM_PROFILE``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Profile = Literal["dev", "demo", "api", "mock"]

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


@dataclass(frozen=True)
class LLMSpec:
    """Resolved per-role model configuration."""

    provider: str
    compile_model: str
    npc_model: str
    keep_alive: str | int | None
    think: bool
    compile_num_ctx: int
    npc_num_ctx: int
    base_url: str = ""
    api_key: str = ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "dev"
    database_url: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'inkquest.db').as_posix()}"

    # 默认离线可玩（clone 即用）；接 Ollama 后改成 dev / demo
    llm_profile: Profile = "mock"
    llm_provider: str = ""
    ollama_base_url: str = "http://localhost:11434"
    llm_timeout: float = 180.0
    llm_think: bool = False
    llm_keep_alive: str = "0"

    dev_compile_model: str = "qwen3:4b"
    dev_npc_model: str = "qwen3:4b"
    demo_compile_model: str = "qwen3:8b"
    demo_npc_model: str = "qwen3:8b"
    demo_keep_alive: str = "10m"
    compile_num_ctx: int = 8192
    npc_num_ctx: int = 4096

    openai_base_url: str = ""
    openai_api_key: str = ""
    openai_compile_model: str = ""
    openai_npc_model: str = ""

    cache_enabled: bool = True
    max_import_chars: int = 200000
    seed_dir: str = "./data/seed"

    @property
    def backend_dir(self) -> Path:
        return BACKEND_DIR

    @property
    def seed_path(self) -> Path:
        p = Path(self.seed_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    def resolve_llm(self, profile: str | None = None) -> LLMSpec:
        """Map a profile (+ optional provider override) to concrete models."""
        name = (profile or self.llm_profile or "dev").strip().lower()
        override = (self.llm_provider or "").strip().lower()

        if name == "mock" or override == "mock":
            return LLMSpec("mock", "mock", "mock", 0, False, 2048, 2048)

        if name == "api" or override == "openai":
            if not self.openai_api_key:
                # keep the app bootable: degrade to mock instead of crashing
                return LLMSpec("mock", "mock", "mock", 0, False, 2048, 2048)
            return LLMSpec(
                provider="openai",
                compile_model=self.openai_compile_model or self.openai_npc_model or "gpt-4o-mini",
                npc_model=self.openai_npc_model or "gpt-4o-mini",
                keep_alive=None,
                think=False,
                compile_num_ctx=self.compile_num_ctx,
                npc_num_ctx=self.npc_num_ctx,
                base_url=self.openai_base_url.rstrip("/"),
                api_key=self.openai_api_key,
            )

        if name == "demo":
            return LLMSpec(
                provider="ollama",
                compile_model=self.demo_compile_model,
                npc_model=self.demo_npc_model,
                keep_alive=self.demo_keep_alive,
                think=self.llm_think,
                compile_num_ctx=self.compile_num_ctx,
                npc_num_ctx=self.npc_num_ctx,
                base_url=self.ollama_base_url.rstrip("/"),
            )

        return LLMSpec(
            provider="ollama",
            compile_model=self.dev_compile_model,
            npc_model=self.dev_npc_model,
            keep_alive=self.llm_keep_alive,
            think=self.llm_think,
            compile_num_ctx=self.compile_num_ctx,
            npc_num_ctx=self.npc_num_ctx,
            base_url=self.ollama_base_url.rstrip("/"),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
