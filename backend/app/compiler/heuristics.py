"""Deterministic offline extraction used when ``LLM_PROFILE=mock``.

Good enough to demo the whole pipeline without a model; the real path uses
JSON-schema constrained decoding in ``extractors.py``.
"""
from __future__ import annotations

import re

from app.domain.schemas import Beat, CharacterCard, ClueCard

NAME_SPEECH = re.compile(r"([\u4e00-\u9fa5]{2,4})(?:说|道|问|答|喊|笑|皱眉|低声|回答|开口|叹)")
ROSTER = re.compile(r"(?:人物|角色|登场人物)[：:]\s*(.+)")
CLUE_WORDS = (
    "钥匙|怀表|信件|日记|药瓶|手套|手帕|刀|绳|脚印|血迹|烛台|钟|门锁|酒杯|烟斗|"
    "戒指|照片|账单|地图|笔记本|茶壶|窗栓|保险柜|划痕|酒渍|烛蜡|账册|讣告|镇静剂|"
    "药箱|残片|锁扣|杯沿|讣"
)
CLUE_RE = re.compile(rf"([\u4e00-\u9fa5]{{1,6}}(?:{CLUE_WORDS}))")
ROOM_RE = re.compile(r"(书房|大厅|客厅|钟楼|厨房|花园|走廊|卧室|餐厅|地下室|阁楼|码头|车站|车厢)")
KEY_RE = re.compile(r"(死|尸体|倒下|血|失踪|发现|钟响|惨叫|断了气)")
TIME_RE = re.compile(r"(午夜|凌晨|傍晚|黄昏|清晨|深夜|第二天|当晚|三年前|\d+点)")
SENT_SPLIT = re.compile(r"(?<=[。！？!?])\s*")


def roster(text: str) -> list[str]:
    m = ROSTER.search(text)
    if not m:
        return []
    names = re.split(r"[、,，\s]+", m.group(1).strip())
    return [n for n in names if 1 < len(n) <= 6][:20]


def extract_characters(text: str) -> list[CharacterCard]:
    names: list[str] = roster(text)
    for m in NAME_SPEECH.finditer(text):
        cand = m.group(1)
        if cand not in names and not any(cand in n or n in cand for n in names):
            names.append(cand)
    # frequency filter keeps real people, drops verbs like "于是"
    freq = {n: text.count(n) for n in names}
    names = [n for n in names if freq.get(n, 0) >= 2 or n in roster(text)]
    out: list[CharacterCard] = []
    for name in names[:12]:
        out.append(
            CharacterCard(
                name=name,
                aliases=[],
                role="故事中的当事人",
                persona="谨慎、有所隐瞒，对陌生问题保持警惕。",
                speech_style="简短、回避",
            )
        )
    return out


def extract_clues(text: str) -> list[ClueCard]:
    seen: dict[str, ClueCard] = {}
    for m in CLUE_RE.finditer(text):
        name = m.group(1)
        if len(name) < 2 or name in seen:
            continue
        window = text[max(0, m.start() - 40): m.end() + 60].replace("\n", " ")
        room_m = ROOM_RE.search(window)
        seen[name] = ClueCard(
            code=f"C{len(seen) + 1:02d}",
            name=name,
            description=window.strip(),
            room=room_m.group(1) if room_m else "",
            is_key=True,
        )
        if len(seen) >= 12:
            break
    return list(seen.values())


def extract_beats(text: str, names: list[str]) -> list[Beat]:
    beats: list[Beat] = []
    for sent in SENT_SPLIT.split(text):
        s = sent.strip()
        if len(s) < 12:
            continue
        who = [n for n in names if n in s][:4]
        where = ROOM_RE.search(s)
        when = TIME_RE.search(s)
        is_key = bool(KEY_RE.search(s))
        if not who and not is_key:
            continue
        beats.append(
            Beat(
                who=who,
                what=s[:160],
                when_hint=when.group(1) if when else "",
                where=where.group(1) if where else "",
                is_secret=("秘密" in s or "隐瞒" in s or "其实" in s),
                is_key=is_key,
            )
        )
        if len(beats) >= 24:
            break
    return beats
