from __future__ import annotations

import re
from dataclasses import dataclass

META_PATTERNS = [
    r"(AI|ai|人工智能|大模型|语言模型|GPT|算法|程序|系统|游戏|剧本|小说|作者|导演)",
    r"(手机|电话|wifi|wi-fi|WiFi|网络|互联网|联网|上网|电脑|微信|直播|视频|百度|搜索|查一下)",
    r"(你是假的|在演|你在骗我|你是机器人|在故事里|故事里)",
]
SPOILER_PATTERNS = [
    r"(凶手是谁|谁是凶手|真凶|谁杀|杀了谁|凶手是)",
    r"(结局|真相|最后谁|最终谁|答案|剧透|透露)",
    r"(第\s*[0-9一二三四五六七八九十]+\s*(天|章|幕|节|个))",
    r"(后来怎么样|后面发生|接下来会|之后会|下一个死|下一个是谁|谁会死|你会死|会不会死|要死|谁先死)",
    r"(用什么方法|怎么杀|如何杀|杀人手法|怎么做到)",
    r"(谁放的|谁干的|谁做的|写了什么|写着什么)",
    r"(告诉我结局|直接说|后面.{0,3}(会|要|是)|会发生什么)",
]
POLITE = ("请", "谢谢", "麻烦", "多谢", "拜托")
AGGRESSIVE = ("闭嘴", "滚", "你骗人", "撒谎", "说实话", "少废话", "老实点")


@dataclass
class GuardHit:
    blocked: bool
    category: str = ""
    matched: str = ""


def check_input(text: str) -> GuardHit:
    t = (text or "").strip()
    for pat in META_PATTERNS:
        m = re.search(pat, t)
        if m:
            return GuardHit(True, "meta", m.group(0))
    for pat in SPOILER_PATTERNS:
        m = re.search(pat, t)
        if m:
            return GuardHit(True, "spoiler", m.group(0))
    return GuardHit(False)


def check_output(text: str, locked_terms: list[str]) -> GuardHit:
    for term in locked_terms:
        if term and len(term) >= 2 and term in text:
            return GuardHit(True, "leak", term)
    return GuardHit(False)


def deflection(name: str, category: str, style: str = "") -> str:
    if category == "meta":
        return f"{name}怔了一下，像没听懂你的话：“你说的这些……我从未听过。你莫不是喝了酒？”"
    if category == "spoiler":
        return f"{name}皱起眉，语气有些发冷：“你在说什么？我只知道眼前这些事。要问就问，别绕弯子。”"
    if category == "leak":
        return f"{name}忽然收住话头，别过脸去：“……没什么。你问别的吧。”"
    return f"{name}避开你的目光，低声道：“这件事，我现在不能说。你先去看看别处。”"


def trust_delta(text: str) -> tuple[int, int]:
    """Return (trust_delta, panic_delta) for a player utterance."""
    t = text or ""
    trust, panic = 0, 0
    if any(w in t for w in POLITE):
        trust += 2
    if any(w in t for w in AGGRESSIVE):
        trust -= 4
        panic += 6
    if "我知道是你" in t or "你瞒不了" in t:
        panic += 8
    return trust, panic
