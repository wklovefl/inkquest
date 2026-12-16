from __future__ import annotations

from app.compiler.entities import (
    clean_characters,
    detect_player_identity,
    is_dead_character,
    is_probable_person,
)
from app.domain.schemas import CharacterCard

RAW = (
    "罗杰·艾克罗伊德先生说：“谢泼德医生，你怎么看？”谢泼德医生回答：“我不知道。”"
    "詹姆斯·谢泼德看了看波罗特先生。卡洛琳小姐说：“就是，没人知道。”"
    "伊丽莎白·拉塞尔对女管家拉塞尔点头，拉塞尔小姐看着厄休拉·伯恩。"
    "厄休拉·波恩低头不语。赫尔克里·波洛侦探笑了。"
    "其他人都沉默。律师和秘书在门外。内政部专家没来。述录音机在桌上。"
    "她知道了。毫无疑，我不得不这么说。门廊里的灯亮着。这么晚了，要我留下。"
) * 3


def test_probable_person_filters_garbage_but_keeps_names() -> None:
    bad = [
        "怎么", "就是", "其他", "没人", "医生", "律师", "秘书", "警司",
        "内政部专家", "述录音机", "她知", "毫无疑", "我不得不", "门廊里的",
        "你刚才", "小矮子", "要我", "这么", "我是",
    ]
    for name in bad:
        assert not is_probable_person(name, "故事中的当事人", RAW), name
    good = ["罗杰·艾克罗伊德", "谢泼德医生", "赫尔克里·波洛", "卡洛琳小姐"]
    for name in good:
        assert is_probable_person(name, "故事中的当事人", RAW), name


def test_clean_characters_merges_aliases_and_caps_count() -> None:
    cards = [
        CharacterCard(name="詹姆斯·谢泼德", aliases=["谢泼德"], role="医生", persona="冷静"),
        CharacterCard(name="谢泼德医生", role="医生", persona="谨慎理性"),
        CharacterCard(name="伊丽莎白·拉塞尔", aliases=["拉塞尔", "拉塞尔小姐"], role="女管家"),
        CharacterCard(name="女管家拉塞尔", role="女管家"),
        CharacterCard(name="厄休拉·伯恩", aliases=["厄休拉·波恩"], role="女仆"),
        CharacterCard(name="厄休拉·波恩", role="女仆"),
        CharacterCard(name="赫尔克里·波洛", aliases=["波洛"], role="侦探"),
        CharacterCard(name="罗杰·艾克罗伊德", aliases=["艾克罗伊德"], role="制造商"),
        CharacterCard(name="卡洛琳小姐", aliases=["卡洛琳"], role="姐姐"),
        *[
            CharacterCard(name=name, role="故事中的当事人")
            for name in ("怎么", "就是", "其他", "没人", "医生", "律师", "述录音机", "她知", "毫无疑")
        ],
    ]
    chars, mapping = clean_characters(cards, RAW)
    names = [c.name for c in chars]
    assert len(names) <= 16
    assert "詹姆斯·谢泼德" in names and "谢泼德医生" not in names
    assert "伊丽莎白·拉塞尔" in names and "女管家拉塞尔" not in names
    assert "厄休拉·伯恩" in names and "厄休拉·波恩" not in names
    assert mapping["谢泼德医生"] == "詹姆斯·谢泼德"
    assert mapping["拉塞尔"] == "伊丽莎白·拉塞尔"
    assert mapping["厄休拉·波恩"] == "厄休拉·伯恩"
    for bad in ("怎么", "就是", "其他", "没人", "医生", "律师", "述录音机", "她知", "毫无疑"):
        assert bad not in names


def test_phantom_suffix_name_is_dropped() -> None:
    raw = "艾克罗伊德小姐说：“罗杰·艾克罗伊德先生来了。”艾克罗伊德小姐很担心。" * 4
    cards = [
        CharacterCard(name="罗杰·艾克罗伊德", role="制造商"),
        CharacterCard(name="伊德小姐", role="故事中的当事人"),
    ]
    chars, _ = clean_characters(cards, raw)
    names = [c.name for c in chars]
    assert "罗杰·艾克罗伊德" in names
    assert "伊德小姐" not in names


def test_dead_characters_are_excluded_from_interrogation() -> None:
    raw = (
        "弗拉尔斯太太死于九月十六日夜里。第二天，人们发现罗杰·艾克罗伊德先生被谋杀。"
        "谢泼德医生说：“弗拉尔斯太太死了，我真难过。”谢泼德医生还活着。"
    ) * 3
    cards = [
        CharacterCard(name="弗拉尔斯太太", role="前教区牧师妻子"),
        CharacterCard(name="罗杰·艾克罗伊德", aliases=["艾克罗伊德先生"], role="制造商"),
        CharacterCard(name="谢泼德医生", role="医生"),
    ]
    assert is_dead_character(cards[0], raw)
    assert is_dead_character(cards[1], raw)
    assert not is_dead_character(cards[2], raw)
    chars, _ = clean_characters(cards, raw)
    assert [c.name for c in chars] == ["谢泼德医生"]


def test_detect_player_identity_prefers_story_detective() -> None:
    cards = [
        CharacterCard(name="赫尔克里·波洛", role="侦探"),
        CharacterCard(name="谢泼德医生", role="医生"),
    ]
    role, you_are, detective = detect_player_identity("罗杰疑案", cards, "赫尔克里·波洛是侦探。")
    assert role == "侦探"
    assert detective == "赫尔克里·波洛"
    assert "侦探" in you_are and "波洛" in you_are

    role2, you_are2, detective2 = detect_player_identity("普通故事", cards[:1], "这是普通故事")
    assert role2 == "侦探" and detective2 == "赫尔克里·波洛"

    role3, you_are3, detective3 = detect_player_identity(
        "无侦探故事", [CharacterCard(name="张三", role="医生")], "张三今天出门了。"
    )
    assert role3 == "调查者" and detective3 == ""
    assert "访客" in you_are3
