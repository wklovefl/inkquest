from __future__ import annotations

import hashlib

from app.compiler.prompts import npc_system_prompt
from app.domain.schemas import TraceStep
from app.game.reply_text import (  # re-exported for tests/callers
    REPLY_SCHEMA,
    extract_reply,
    normalize_reply,
    sanitize_reply,
    to_first_person,
)
from app.llm.base import LLMClient

__all__ = [
    "NpcAgent",
    "REPLY_SCHEMA",
    "extract_reply",
    "normalize_reply",
    "sanitize_reply",
    "to_first_person",
]


class NpcAgent:
    """Perception -> memory -> decision -> generation -> guard."""

    def __init__(self, client: LLMClient, *, offline: bool = False) -> None:
        self.client = client
        self.offline = offline

    async def reply(
        self,
        *,
        name: str,
        role: str,
        persona: str,
        speech_style: str,
        memories: list[str],
        trust: int,
        panic: int,
        mood: str,
        player_text: str,
        evidence_name: str | None = None,
        secret_hint: str | None = None,
        world_context: str = "",
        suspects: list[str] | None = None,
    ) -> tuple[str, list[TraceStep]]:
        memories = [to_first_person(m, name) for m in memories]
        trace = [
            TraceStep(step="感知", detail=f"玩家对你说：{player_text[:40] or '（沉默）'}"),
            TraceStep(step="记忆检索", detail=f"注入可见记忆 {len(memories)} 条（已按幕/信任/证据过滤）"),
        ]
        if evidence_name:
            trace.append(TraceStep(step="出示证据", detail=f"{evidence_name}（慌张+20）"))

        if self.offline:
            text = self._offline_reply(
                name=name,
                memories=memories,
                player_text=player_text,
                evidence_name=evidence_name,
                secret_hint=secret_hint,
                panic=panic,
                trust=trust,
                suspects=suspects,
            )
        else:
            system = npc_system_prompt(
                name=name, role=role, persona=persona, speech_style=speech_style,
                memories=memories, trust=trust, panic=panic, mood=mood,
                world_context=world_context,
            )
            user = player_text
            if evidence_name:
                user += f"\n（你把「{evidence_name}」放在桌上推到他面前。）"
            seed = int(hashlib.sha256(player_text.encode("utf-8")).hexdigest()[:8], 16) % 100000
            raw = await self.client.complete(
                user, system=system, temperature=0.7, seed=seed, json_schema=REPLY_SCHEMA
            )
            text = sanitize_reply(extract_reply(raw))
            text = normalize_reply(text, name)
            echoes_question = len(player_text) >= 6 and player_text.strip("。！？ ") in text
            if len(text) < 6 or echoes_question:
                text = self._offline_reply(
                    name=name, memories=memories, player_text=player_text,
                    evidence_name=evidence_name, secret_hint=secret_hint,
                    panic=panic, trust=trust, suspects=suspects,
                )
                trace.append(TraceStep(step="清洗", detail="模型输出是思考过程，已回退为模板台词"))
        trace.append(TraceStep(step="决策", detail=f"信任 {trust} / 慌张 {panic} / 情绪 {mood}"))
        trace.append(TraceStep(step="生成", detail="离线模板引擎" if self.offline else f"模型 {self.client.model}"))
        return text, trace

    def template_reply(self, **kwargs: object) -> str:
        """Public fallback used when a live model fails mid-demo."""
        return self._offline_reply(**kwargs)  # type: ignore[arg-type]

    def _offline_reply(
        self,
        *,
        name: str,
        memories: list[str],
        player_text: str,
        evidence_name: str | None,
        secret_hint: str | None,
        panic: int,
        trust: int,
        suspects: list[str] | None = None,
    ) -> str:
        seed = int(hashlib.sha256((name + player_text).encode("utf-8")).hexdigest()[:8], 16)
        quotes = [m for m in memories if not m.startswith("我的身份")]
        identity = next((m for m in memories if m.startswith("我的身份")), "")
        mem = to_first_person(quotes[seed % len(quotes)], name) if quotes else ""
        if not mem and identity:
            ident = identity.split("；")[0].split("。")[0].strip()
            mem = to_first_person(ident, name)
            mem = mem.replace("我的身份是", "我是").replace("我的身份：", "我是")
        hint = to_first_person(secret_hint or "", name)

        if evidence_name and hint:
            return f"“……你从哪儿翻出来的？”我压低声音，“好吧，我确实瞒了一件事：{hint[:40]}”"
        if evidence_name:
            return "“这东西证明不了什么。谁都有不愿提的事。”"
        if any(key in player_text for key in ("可疑", "怀疑", "嫌疑")):
            if suspects:
                pick = suspects[seed % len(suspects)]
                return f"“要我说，{pick}有点不对劲。别的我不敢乱讲。”"
            return "“我只知道自己的事，不瞎猜。”"
        if panic >= 70:
            return f"“别问了！{mem[:36] if mem else '我什么都不知道'}”"
        if trust >= 60 and mem:
            return f"“……{mem[:46]}”"
        if mem:
            return f"“{mem[:38]}……别的我不便多说。”"
        return "“我知道的不多……别的我不便多说。”"
