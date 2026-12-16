"""Deterministic cleanup for LLM-extracted characters and player-role detection.

Small local models (e.g. qwen3:4b) often turn ordinary words ("怎么", "就是",
"没人", "述录音机") into character cards and duplicate one person under several
names ("詹姆斯·谢泼德" / "谢泼德医生"). This module filters and merges candidates
using only the source text, so results stay predictable and testable.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from app.domain.schemas import CharacterCard

MAX_CHARACTERS = 16

GENERIC_ROLES = {
    "", "故事中的当事人", "当事人", "相关人物", "叙述者", "神秘人物",
    "已故人物", "需要打探对象", "嫌疑人", "住客", "客人", "某人", "群众",
}

ROLE_WORDS = {
    "医生", "女医生", "律师", "女律师", "秘书", "警司", "警督", "警长", "警监", "警官",
    "上校", "少校", "上尉", "中尉", "将军", "局长", "处长", "科长", "队长", "船长", "大副",
    "管家", "女管家", "厨师", "女仆", "女佣", "司机", "护士", "教师", "老师", "教授",
    "院长", "主任", "经理", "老板", "太太", "夫人", "女士", "小姐", "先生", "大人",
    "老爷", "少爷", "姑娘", "专家", "顾问", "侦探", "嫌疑人", "当事人", "叙述者", "访客",
}

STOP_WORDS = {
    "什么", "怎么", "怎样", "为什么", "为何", "如果", "因为", "所以", "但是", "不过",
    "然后", "于是", "虽然", "尽管", "而且", "并且", "或者", "还是", "就是", "只是",
    "只有", "只要", "已经", "正在", "可以", "应该", "必须", "需要", "能够", "没有",
    "不是", "不会", "不能", "不要", "没人", "其他", "其它", "别的", "自己", "大家",
    "我们", "你们", "他们", "她们", "它们", "咱们", "这个", "那个", "这些", "那些",
    "一个", "一些", "这种", "那种", "这么", "那么", "这样", "那样", "刚才", "现在",
    "当时", "那时", "这里", "那里", "哪里", "门廊", "屋里", "房间", "院子", "楼上",
    "楼下", "毫无", "不得不", "是不是", "有没有", "不知道", "觉得", "看到", "听见",
    "说道", "问道", "答道", "声音", "事情", "东西", "时候", "地方", "一点", "一起",
    "一遍", "一下", "有些", "这时", "那天", "我是", "要我", "你刚", "你刚才",
}

BAD_START = (
    "我", "你", "他", "她", "它", "您", "这", "那", "哪", "谁",
    "怎么", "什么", "为什么", "如果", "因为", "所以", "但是", "不过", "然后",
    "于是", "虽然", "而且", "并且", "或者", "还是", "就是", "只是", "只有",
    "已经", "正在", "可以", "应该", "必须", "需要", "能够", "没有", "不是",
    "不会", "不能", "不要", "没人", "其他", "其它", "别的", "自己", "大家",
    "我们", "你们", "他们", "她们", "它们", "咱们", "这个", "那个", "这些",
    "那些", "一点", "有些", "这时", "那时", "刚才", "现在", "当时",
)
BAD_SUFFIX = ("的", "了", "着", "过", "吗", "呢", "吧", "啊", "呀", "嘛", "哦", "哈", "啦", "咯", "呗", "么")

ORG_WORDS = (
    "内政部", "外交部", "警察局", "警署", "政府", "部门", "公司", "委员会",
    "协会", "医院", "报社", "银行", "学校", "事务所", "议会", "内阁",
)
OBJECT_WORDS = (
    "录音机", "收音机", "打字机", "电话", "钥匙", "怀表", "信件", "文件", "报纸",
    "账本", "账册", "酒杯", "雪茄", "香烟", "汽车", "马车", "火车", "轮船", "飞机",
    "药瓶", "毒药", "手枪", "刀子", "绳子", "蜡烛", "钟",
)

TITLE_SUFFIXES = (
    "女管家", "男管家", "医生", "律师", "秘书", "警司", "警督", "警长", "警监", "上校",
    "少校", "上尉", "中尉", "将军", "局长", "处长", "科长", "队长", "船长", "大副",
    "管家", "厨师", "女仆", "女佣", "司机", "护士", "教师", "老师", "教授", "院长",
    "主任", "经理", "老板", "太太", "夫人", "女士", "小姐", "先生", "大人", "老爷",
    "少爷", "姑娘", "专家", "顾问", "侦探",
)
TITLE_PREFIXES = (
    "女管家", "男管家", "管家", "厨师", "女仆", "女佣", "律师", "秘书", "医生",
    "警司", "警督", "警长", "警监", "上校", "少校", "上尉", "侦探", "老管家",
)
SALUTATIONS = ("太太", "夫人", "小姐", "先生", "女士", "大人", "老爷", "少爷")


def clean_name_text(name: str) -> str:
    return re.sub(r"[\s\"'“”‘’「」《》]", "", name or "").strip("，,。.、；;：:")


def _strip_titles(text: str) -> str:
    t = clean_name_text(text)
    changed = True
    while changed and t:
        changed = False
        for prefix in TITLE_PREFIXES:
            if t.startswith(prefix) and len(t) - len(prefix) >= 2:
                t = t[len(prefix):].lstrip("· ")
                changed = True
                break
        for suffix in TITLE_SUFFIXES:
            if t.endswith(suffix) and len(t) - len(suffix) >= 2:
                t = t[: -len(suffix)].rstrip("· ")
                changed = True
                break
    return t


def _has_title(name: str) -> bool:
    core = _strip_titles(name)
    return bool(core) and core != name


def _tokens(name: str) -> list[str]:
    out: list[str] = []

    def add(value: str) -> None:
        value = value.strip(" ·.")
        if 2 <= len(value) <= 16 and value not in out:
            out.append(value)

    for base in (clean_name_text(name), _strip_titles(name)):
        add(base)
        if "·" in base:
            for part in base.split("·"):
                add(part)
    return out


def _all_keys(card: CharacterCard) -> list[str]:
    keys: list[str] = []
    for value in [card.name, *(card.aliases or [])]:
        for token in _tokens(value):
            if token not in keys:
                keys.append(token)
    return keys


def _max_freq(raw_text: str, tokens: list[str]) -> int:
    return max((raw_text.count(token) for token in tokens), default=0)


_ACTIONS = "说|道|问|答|笑|叹|喊|叫|看|望|低声|沉默|点头|摇头|皱眉|回答|开口|解释|站|坐|走|进|出|拿|放|想|知|是|的"


def _context_count(raw_text: str, tokens: list[str]) -> int:
    if not tokens:
        return 0
    alt = "|".join(re.escape(t) for t in tokens)
    pattern = re.compile(rf"(?:{alt}).{{0,2}}(?:{_ACTIONS})|(?:对|向|跟|和|问|叫|请|让|把)(?:{alt})")
    return len(pattern.findall(raw_text))


def is_probable_person(name: str, role: str, raw_text: str) -> bool:
    name = clean_name_text(name)
    role = (role or "").strip()
    if len(name) < 2 or len(name) > 16:
        return False
    if not re.fullmatch(r"[\u4e00-\u9fffA-Za-z·.\-]+", name):
        return False
    if name in STOP_WORDS or name in ROLE_WORDS or name in GENERIC_ROLES:
        return False
    if any(name.startswith(prefix) for prefix in BAD_START):
        return False
    if name.endswith(BAD_SUFFIX):
        return False
    if any(word in name for word in STOP_WORDS if len(word) >= 2):
        return False
    if any(word in name for word in OBJECT_WORDS):
        return False
    if any(org in name for org in ORG_WORDS) and any(word in name for word in ROLE_WORDS):
        return False
    if re.fullmatch(r"[小大老胖瘦高矮][\u4e00-\u9fff]{1,2}子", name):
        return False
    if _strip_titles(name) in ROLE_WORDS:
        return False
    tokens = _tokens(name)
    if _max_freq(raw_text, tokens) < 2:
        return False
    core = _strip_titles(name)
    specific_role = role not in GENERIC_ROLES
    if not (specific_role or "·" in name or _has_title(name) or _context_count(raw_text, tokens) >= 1):
        return False
    return bool(core)


def _similar(a: str, b: str) -> bool:
    if a == b:
        return True
    if SequenceMatcher(None, a, b).ratio() >= 0.5:
        return True
    return False


def _same_person(card_a: CharacterCard, card_b: CharacterCard) -> bool:
    keys_a = set(_all_keys(card_a))
    keys_b = set(_all_keys(card_b))
    shared = keys_a & keys_b
    name_a, name_b = clean_name_text(card_a.name), clean_name_text(card_b.name)
    parts_a = name_a.split("·") if "·" in name_a else []
    parts_b = name_b.split("·") if "·" in name_b else []
    for token in shared:
        if len(parts_a) >= 2 and len(parts_b) >= 2 and token == parts_a[0] == parts_b[0]:
            if parts_a[-1] != parts_b[-1] and not _similar(parts_a[-1], parts_b[-1]):
                continue
        if len(parts_a) >= 2 and any(name_b.endswith(s) for s in SALUTATIONS):
            if parts_a[-1] in name_b and parts_a[0] not in name_b:
                continue
        if len(parts_b) >= 2 and any(name_a.endswith(s) for s in SALUTATIONS):
            if parts_b[-1] in name_a and parts_b[0] not in name_a:
                continue
        return True
    core_a, core_b = _strip_titles(name_a), _strip_titles(name_b)
    if core_a and core_b and len(core_a) >= 3 and len(core_b) >= 3 and (core_a in core_b or core_b in core_a):
        return True
    return False


DEAD_ROLE_MARKERS = ("已故", "死者", "被害人", "受害者", "遇害", "已去世", "已死", "亡故")

_DEATH_PREDICATE = (
    r"(?:"
    r"(?:已于|已经|已|突然|昨晚|昨夜|也|都|竟|竟然|在家中|在书房|在卧室|在客厅)?"
    r"(?:去世|逝世|病逝|身亡|丧命|咽气|断气|离世|不在了)"
    r"|(?:已于|已经|已|突然|昨晚|昨夜)?(?:死了|死去|死亡|死于|死在|死)"
    r"|(?:被|遭|被人|遭人|惨遭)?(?:杀害|杀死|谋杀|刺死|毒死|勒死|砍死|射杀|枪杀|遇害|遇刺)"
    r"|的?(?:尸体|遗体|葬礼|命案|之死)"
    r"|(?:已经|已)?成(?:了|为)?(?:一具)?尸体"
    r")"
)
_HONORIFICS = r"(?:先生|太太|小姐|女士|夫人|医生|上校|少校|警督|警长|警司)?"


def is_dead_character(card: CharacterCard, raw_text: str) -> bool:
    """True for murder victims / people already dead before the investigation."""
    role = (card.role or "").strip()
    if any(marker in role for marker in DEAD_ROLE_MARKERS):
        return True
    names = [clean_name_text(card.name), *[clean_name_text(a) for a in (card.aliases or [])]]
    for name in dict.fromkeys(n for n in names if len(n) >= 2):
        pattern = re.compile(re.escape(name) + _HONORIFICS + _DEATH_PREDICATE)
        if pattern.search(raw_text):
            return True
    return False


def _alias_allowed(alias: str, canonical_name: str) -> bool:
    alias = alias.strip(" ·.")
    if not (2 <= len(alias) <= 16) or alias == canonical_name:
        return False
    if alias in ROLE_WORDS or alias in STOP_WORDS or alias in GENERIC_ROLES:
        return False
    if any(alias.startswith(prefix) for prefix in BAD_START) or alias.endswith(BAD_SUFFIX):
        return False
    if any(alias.endswith(s) for s in SALUTATIONS) and not canonical_name.endswith(alias[-2:]):
        return False
    return True


def clean_characters(
    cards: list[CharacterCard], raw_text: str, max_count: int = MAX_CHARACTERS
) -> tuple[list[CharacterCard], dict[str, str]]:
    """Filter fabricated names, merge duplicate people, cap count, map aliases."""
    candidates: list[dict] = []
    seen: set[str] = set()
    for card in cards:
        name = clean_name_text(card.name)
        if not name or name in seen:
            continue
        if not is_probable_person(name, card.role or "", raw_text):
            continue
        if is_dead_character(card, raw_text):
            continue
        seen.add(name)
        clone = card.model_copy(deep=True)
        clone.name = name
        tokens = _tokens(name)
        for alias in clone.aliases or []:
            for token in _tokens(alias):
                if token not in tokens:
                    tokens.append(token)
        freq = _max_freq(raw_text, tokens)
        ctx = _context_count(raw_text, tokens)
        specific = (card.role or "").strip() not in GENERIC_ROLES
        score = (
            min(freq, 300)
            + (80 if "·" in name else 0)
            + (40 if specific else 0)
            + (30 if _has_title(name) else 0)
            + min(ctx * 5, 60)
        )
        candidates.append(
            {"card": clone, "name": name, "tokens": tokens, "freq": freq, "score": score, "order": len(candidates)}
        )
    if not candidates:
        return [], {}

    parent = list(range(len(candidates)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(len(candidates)):
        for j in range(i + 1, len(candidates)):
            if _same_person(candidates[i]["card"], candidates[j]["card"]):
                union(i, j)

    groups: dict[int, list[dict]] = {}
    for index, item in enumerate(candidates):
        groups.setdefault(find(index), []).append(item)

    merged: list[tuple[CharacterCard, int]] = []
    for members in groups.values():
        members.sort(key=lambda x: (("·" in x["name"]), x["score"], -x["order"]), reverse=True)
        canonical_entry = members[0]
        canonical = canonical_entry["card"].model_copy(deep=True)
        canonical.name = canonical_entry["name"]
        aliases: list[str] = []
        for alias in [*(canonical.aliases or []), *[m["name"] for m in members[1:]], *[t for m in members for t in m["tokens"]]]:
            if _alias_allowed(alias, canonical.name) and alias not in aliases:
                aliases.append(alias)
        canonical.aliases = aliases[:12]
        role_member = next(
            (m for m in members if (m["card"].role or "").strip() not in GENERIC_ROLES), canonical_entry
        )
        canonical.role = (role_member["card"].role or canonical.role or "故事中的当事人").strip()
        persona = max((m["card"].persona or "" for m in members), key=len)
        if persona:
            canonical.persona = persona
        style = max((m["card"].speech_style or "" for m in members), key=len)
        if style:
            canonical.speech_style = style
        merged.append((canonical, max(m["score"] for m in members)))

    merged.sort(key=lambda item: item[1], reverse=True)
    chars = [item[0] for item in merged[:max_count]]

    # Drop suffix phantoms such as "伊德小姐" carved out of "艾克罗伊德小姐".
    cores = [(c, _strip_titles(c.name)) for c in chars]
    kept: list[CharacterCard] = []
    for card, core in cores:
        phantom = False
        if _has_title(card.name) and (card.role or "").strip() in GENERIC_ROLES and len(core) == 2:
            for other, other_core in cores:
                if other is card:
                    continue
                if len(other_core) > len(core) and core in other_core:
                    phantom = True
                    break
        if not phantom:
            kept.append(card)
    chars = kept or chars[:3]

    alias_map: dict[str, str] = {}
    for card in chars:
        alias_map[card.name] = card.name
        for alias in card.aliases or []:
            alias_map.setdefault(alias, card.name)
    return chars, alias_map


DETECTIVE_WORDS = ("侦探", "探长", "警探", "调查员")


def detect_player_identity(title: str, chars: list[CharacterCard], raw_text: str) -> tuple[str, str, str]:
    """Return (your_role, you_are, detective_name).

    If the story has a character whose role is 侦探/探长, the player plays that
    detective (and the character is removed from the suspect list by the caller).
    """
    detective: CharacterCard | None = None
    role_label = ""
    for card in chars:
        role = card.role or ""
        for word in DETECTIVE_WORDS:
            if word in role:
                detective = card
                role_label = word
                break
        if detective is not None:
            break
    if detective is not None:
        return (
            role_label,
            f"你是{role_label}{detective.name}，受邀调查「{title}」发生的案件。",
            detective.name,
        )
    if any(word in raw_text for word in DETECTIVE_WORDS):
        return "侦探", f"你是受托调查「{title}」的侦探，负责查明真相。", ""
    return "调查者", f"你是受邀来到「{title}」的访客，也是这场调查的记录者。", ""

