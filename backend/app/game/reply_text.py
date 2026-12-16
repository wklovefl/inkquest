"""Helpers for keeping NPC replies in character (first person, no meta talk)."""
from __future__ import annotations

import json
import re

REPLY_SCHEMA = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
}

ANALYSIS_MARKERS = (
    "首先", "其次", "我需要", "我要分析", "作为角色", "角色扮演", "分析这个",
    "根据你的", "好的，", "用户问", "玩家问", "回答应该", "我可以回答",
    "当前状态", "信任度", "慌张度", "情绪平静", "所以我应该",
    "这是一个关于", "用户", "询问", "问题", "回答",
)
# Stronger signals: these only appear when the model is reciting its prompt /
# rules / chain of thought, never in actual dialogue.
HARD_META = (
    "回顾我的人设", "回顾人设", "我的人设", "根据规则", "按规则", "输出格式",
    "不可违反", "我只知道上面", "我只知道以上", "被问到不知道", "绝不猜测",
    "这是一个直接要求", "用户要求", "用户问", "角色设定", "提示词", "system prompt",
    "规则：", "规则:", "回答策略", "我需要先", "让我想想", "分析一下",
    "作为AI", "作为 AI", "语言模型", "不能违反", "不要违反",
    "我只活在故事发生", "不知道现代科技", "不用Markdown", "禁止用括号",
    "内部设定", "严格遵守", "当前确实知道", "确实知道的事", "不能复述",
    "向玩家提及", "任何字句", "提到儿子时会", "说话要短句", "说话要",
    "敏感话题", "回避大事", "承认小事", "擅长的方式", "不直接说",
    "保持神秘感", "既符合", "要体现", "我可以提到", "可能指某个",
    "用户没说", "回答思路", "可能的回答", "第一句", "第二句", "作为大副",
    "我得想", "让我编", "我需要假设", "符合他的身份", "符合角色",
)
META_PREFIX = ("作为", "从设定", "根据设定", "按照设定", "考虑到")
# Generic words that are innocent once, but a cluster of them in one reply is
# the model narrating its own reasoning instead of speaking as the character.
META_HINTS = (
    "设定", "人设", "角色", "规则", "玩家", "用户", "分析", "思路",
    "策略", "暗示", "体现", "符合", "第一人称", "第三人称", "扮演", "格式",
)
BULLETS = re.compile(r"\n\s*(?:[-*•]|\d+[.、])\s*")
QUOTED = re.compile(r"“([^”]{4,})”")
QUOTED_ASCII = re.compile(r"\"([^\"]{6,})\"")
SENTENCE = re.compile(r"(?<=[。！？!?])")
# Prompt/question fragments some small models echo verbatim instead of answering.
ECHO_FRAGMENTS = ("把你知道的都告诉我", "把知道的都说出来", "你知道的一切", "请告诉我所有")


def _is_hard_meta(text: str) -> bool:
    if any(marker in text for marker in HARD_META):
        return True
    if BULLETS.search(text):
        return True
    return len({hint for hint in META_HINTS if hint in text}) >= 2


def to_first_person(text: str, name: str) -> str:
    """Rewrite third-person memories ("老周在擦灯罩") as "我在擦灯罩"."""
    text = (text or "").strip()
    if not text or not name:
        return text
    text = text.replace(name, "我")
    while "我我" in text:
        text = text.replace("我我", "我")
    return text


def sanitize_reply(text: str) -> str:
    """Strip chain-of-thought / meta talk that some small models leak as content."""
    text = (text or "").strip()
    if not text:
        return ""
    quotes = [q.strip() for q in QUOTED.findall(text) if len(q.strip()) >= 6]
    quotes += [q.strip() for q in QUOTED_ASCII.findall(text) if len(q.strip()) >= 6]
    hard_meta = _is_hard_meta(text)
    has_meta = (
        hard_meta
        or any(marker in text for marker in ANALYSIS_MARKERS)
        or text.lstrip().startswith(META_PREFIX)
    )
    # A long block that recites rules usually contains arbitrary quoted fragments
    # from the prompt; never trust quotes mined out of it.
    if hard_meta and len(text) > 90:
        return ""
    if quotes and has_meta:
        candidate = max(quotes, key=len)[:300].strip()
        if _is_hard_meta(candidate):
            return ""
        if len(candidate) < 24 and any(f in candidate for f in ECHO_FRAGMENTS):
            return ""
        return candidate
    if hard_meta:
        return ""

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
    if len(cleaned) < 24 and any(f in cleaned for f in ECHO_FRAGMENTS):
        return ""
    return cleaned[:300].strip()


def normalize_reply(text: str, name: str) -> str:
    """Force an NPC line into first person and drop third-person narration."""
    text = (text or "").strip()
    if not text:
        return ""
    speakers = ["你", "答", "角色", "我"]
    if name:
        speakers.insert(0, name)
    alt = "|".join(re.escape(s) for s in speakers)
    text = re.sub(rf"^(?:{alt})\s*[：:]\s*", "", text).strip()
    if name:
        # "老周避开了你的视线：" / "老周沉默片刻，低声说：" -> drop the narration
        text = re.sub(rf"^{re.escape(name)}[^“”\"'\n]{{0,28}}[：:]\s*", "", text).strip()
    if len(text) > 1 and text[0] in "“\"「" and text[-1] in "”\"」":
        text = text[1:-1].strip()
    if name:
        text = to_first_person(text, name)
    text = re.sub(r"^我\s*[：:]\s*", "", text).strip()
    return text[:300]


def extract_reply(raw: str) -> str:
    """Pull the dialogue out of ``{"reply": "..."}`` (or return plain text as-is)."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        data = json.loads(raw)
    except Exception:
        return raw
    if isinstance(data, dict):
        for key in ("reply", "content", "text"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return raw
