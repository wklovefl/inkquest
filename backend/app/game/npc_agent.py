from __future__ import annotations

import hashlib
import re

from app.compiler.prompts import npc_system_prompt
from app.domain.schemas import TraceStep
from app.llm.base import LLMClient


ANALYSIS_MARKERS = (
    "首先", "其次", "我需要", "我要分析", "作为角色", "角色扮演", "分析这个",
    "根据你的", "好的，", "用户问", "玩家问", "回答应该", "我可以回答",
    "当前状态", "信任度", "慌张度", "情绪平静", "所以我应该",
    "这是一个关于", "用户", "询问", "问题", "回答",
)
META_PREFIX = ("作为", "从设定", "根据设定", "按照设定", "考虑到")
QUOTED = re.compile(r"“([^”]{4,})”")
SENTENCE = re.compile(r"(?<=[。！？!?])")


def sanitize_reply(text: str) -> str:
    """Strip chain-of-thought / meta talk that some small models leak as content."""
    text = (text or "").strip()
    if not text:
        return text
    quotes = [q for q in QUOTED.findall(text) if len(q) >= 6]
    has_meta = any(marker in text for marker in ANALYSIS_MARKERS) or text.lstrip().startswith(META_PREFIX)
    if quotes and has_meta:
        return max(quotes, key=len)[:300].strip()

    sentences = [s.strip() for s in SENTENCE.split(text) if s.strip()]
    kept = []
    for sentence in sentences:
        if any(marker in sentence for marker in ANALYSIS_MARKERS):
            continue
        if sentence.startswith(META_PREFIX):
            continue
        lone_quote = QUOTED.fullmatch(sentence.strip("。！？!? "))
        if lone_quote and len(lone_quote.group(1)) < 6:
            continue
        kept.append(sentence)
    cleaned = "".join(kept).strip()
    cleaned = re.sub(r"^(你|答|角色|我)\s*[：:]\s*", "", cleaned).strip()
    if len(cleaned) < 6:
        return ""
    return cleaned[:300].strip()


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
    ) -> tuple[str, list[TraceStep]]:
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
            )
        else:
            system = npc_system_prompt(
                name=name, role=role, persona=persona, speech_style=speech_style,
                memories=memories, trust=trust, panic=panic, mood=mood,
            )
            user = player_text
            if evidence_name:
                user += f"\n（你把「{evidence_name}」放在桌上推到他面前。）"
            seed = int(hashlib.sha256(player_text.encode("utf-8")).hexdigest()[:8], 16) % 100000
            text = await self.client.complete(user, system=system, temperature=0.7, seed=seed)
            text = sanitize_reply(text)
            echoes_question = len(player_text) >= 6 and player_text.strip("。！？ ") in text
            if len(text) < 6 or echoes_question:
                text = self._offline_reply(
                    name=name, memories=memories, player_text=player_text,
                    evidence_name=evidence_name, secret_hint=secret_hint,
                    panic=panic, trust=trust,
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
    ) -> str:
        seed = int(hashlib.sha256((name + player_text).encode("utf-8")).hexdigest()[:8], 16)
        quotes = [m for m in memories if not m.startswith("我的身份")]
        mem = quotes[seed % len(quotes)] if quotes else ""

        if evidence_name and secret_hint:
            return (
                f"{name}的目光落在「{evidence_name}」上，手指微微发颤。"
                f"“……你从哪儿翻出来的？”他压低声音，“好吧，我确实瞒了一件事：{secret_hint[:40]}”"
            )
        if evidence_name:
            return f"{name}扫了一眼「{evidence_name}」，摇头道：“这东西证明不了什么。岛上的人，各有各的秘密。”"
        if panic >= 70:
            return f"{name}忽然拔高了声音：“别问了！{mem[:36] if mem else '我什么都不知道'}”——说完他自己也愣住了。"
        if trust >= 60 and mem:
            return f"{name}沉默了一会儿，低声道：“{mem[:46]}”"
        if mem:
            return f"{name}避开了你的视线：“{mem[:38]}……别的我不便多说。”"
        return f"{name}看了你一眼，没有说话，只把杯子往桌子里侧挪了挪。"
