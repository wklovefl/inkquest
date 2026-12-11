"""Map free-text appearance/role to deterministic drawing parameters."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

HAIR_COLORS = {
    "黑": "#2c2a33", "银": "#cfd4dd", "白": "#e6e2d8", "灰": "#8b8f96",
    "棕": "#6b4a34", "栗": "#7a5238", "金": "#c9a45c", "红": "#8e3b3b",
    "蓝": "#3d5a80", "绿": "#4f6f52", "紫": "#5d4a72",
}
HAIR_STYLES = {
    "马尾": "ponytail", "辫": "braid", "盘发": "bun", "发髻": "bun",
    "长发": "long", "卷发": "curly", "短发": "short", "寸头": "buzz",
    "光头": "bald", "齐肩": "long",
}
OUTFITS = {
    "白大褂": "labcoat", "医生": "labcoat", "护士": "labcoat",
    "围裙": "apron", "女仆": "apron", "佣": "apron",
    "西装": "suit", "律师": "suit", "商人": "suit",
    "风衣": "trench", "侦探": "trench", "调查": "trench",
    "长衫": "changshan", "管家": "vest", "礼服": "gown", "裙": "gown",
    "警": "uniform", "制服": "uniform",
}
ACCESSORIES = {
    "眼镜": "glasses", "镜片": "glasses", "单片": "monocle",
    "帽": "hat", "礼帽": "hat", "斗笠": "hat",
    "烟斗": "pipe", "雪茄": "pipe", "烟": "pipe",
    "怀表": "watch", "围巾": "scarf", "伤疤": "scar", "疤": "scar",
    "胡子": "beard", "胡须": "beard", "戒指": "ring",
}
AGES = {
    "十九": "young", "十八": "young", "二十": "young", "少年": "young", "年轻": "young",
    "三十": "mature", "四十": "mature", "中年": "mature",
    "五十": "elder", "六十": "elder", "七十": "elder", "老": "elder", "花白": "elder",
}
PALETTES = [
    {"bg1": "#241d18", "bg2": "#3a2c20", "glow": "#c9a45c"},
    {"bg1": "#1b2630", "bg2": "#2b4050", "glow": "#8fb6c9"},
    {"bg1": "#2a1c22", "bg2": "#4a2b33", "glow": "#d08a86"},
    {"bg1": "#1d2a22", "bg2": "#33463a", "glow": "#9dbb9a"},
    {"bg1": "#22202c", "bg2": "#3a3550", "glow": "#a99bd0"},
    {"bg1": "#2b2416", "bg2": "#4a3c22", "glow": "#e0c078"},
]
OUTFIT_COLORS = {
    "labcoat": {"main": "#eae6db", "shade": "#cfcabf", "accent": "#7f9aa8"},
    "apron": {"main": "#4a3f38", "shade": "#372e29", "accent": "#d8cfc0"},
    "suit": {"main": "#2f3540", "shade": "#232833", "accent": "#8e3b3b"},
    "trench": {"main": "#6b5a44", "shade": "#544634", "accent": "#2f3540"},
    "changshan": {"main": "#3a3f3a", "shade": "#2b2f2b", "accent": "#c9a45c"},
    "vest": {"main": "#3b3440", "shade": "#2c2732", "accent": "#c9a45c"},
    "gown": {"main": "#4a2b33", "shade": "#3a2128", "accent": "#d8b46a"},
    "uniform": {"main": "#2b3442", "shade": "#202732", "accent": "#c9a45c"},
}
SKIN = {"base": "#f0d3b8", "shade": "#ddb99c", "line": "#2a2118"}


@dataclass
class Look:
    hair_style: str = "short"
    hair_color: str = "#2c2a33"
    outfit: str = "suit"
    outfit_main: str = "#2f3540"
    outfit_shade: str = "#232833"
    accent: str = "#c9a45c"
    accessories: set[str] = field(default_factory=set)
    age: str = "mature"
    palette: dict = field(default_factory=lambda: PALETTES[0])
    seed: int = 0


def _pick(text: str, table: dict) -> str:
    for key, value in table.items():
        if key in text:
            return value
    return ""


def parse_look(name: str, role: str, persona: str, appearance: str, seed_text: str) -> Look:
    text = appearance or ""
    role_text = f"{role} {persona}"
    seed = int(hashlib.sha256((seed_text or name).encode("utf-8")).hexdigest()[:8], 16)

    look = Look(seed=seed)
    look.palette = PALETTES[seed % len(PALETTES)]
    look.hair_color = _pick(text, HAIR_COLORS) or _pick(role_text, HAIR_COLORS) or ["#2c2a33", "#4a3a30", "#5a4a40"][seed % 3]
    style = _pick(text, HAIR_STYLES) or _pick(role_text, HAIR_STYLES)
    if not style:
        female = any(w in (text + role_text) for w in ("女", "她", "姆", "姨", "婶", "棠", "素", "梨", "小姐", "太太"))
        if look.age == "elder":
            style = "bun" if female else "short"
        elif female:
            style = ["long", "ponytail", "short"][seed % 3]
        else:
            style = "short"
    look.hair_style = style
    look.outfit = _pick(text, OUTFITS) or _pick(role_text, OUTFITS) or "suit"
    look.age = _pick(text, AGES) or _pick(role_text, AGES) or ("young" if seed % 3 == 0 else "mature")
    colors = OUTFIT_COLORS.get(look.outfit, OUTFIT_COLORS["suit"])
    look.outfit_main = colors["main"]
    look.outfit_shade = colors["shade"]
    look.accent = colors["accent"]
    for key, value in ACCESSORIES.items():
        if key in text or (key in role_text and key not in ("烟",)):
            look.accessories.add(value)
    if look.age == "elder" and ("胡" in text or "须" in text):
        look.accessories.add("beard")
    return look