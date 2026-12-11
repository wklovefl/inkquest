from app.compiler.pipeline import _clean_name, _merge_characters, _merge_clues
from app.domain.schemas import CharacterCard, ClueCard


def test_clean_name_drops_punctuation_and_noise():
    assert _clean_name("沈砚：") == "沈砚"
    assert _clean_name(" 严伯。") == "严伯"
    assert _clean_name("角色") == ""
    assert _clean_name("甲") == ""


def test_merge_characters_merges_truncated_names():
    acc = [CharacterCard(name="沈砚秋", role="庄园主")]
    _merge_characters(acc, [CharacterCard(name="沈砚：", role="庄园主人")])
    assert len(acc) == 1
    assert acc[0].name == "沈砚秋"
    assert "沈砚" in acc[0].aliases


def test_merge_prefers_longer_name_as_canonical():
    acc = [CharacterCard(name="沈砚", role="庄园主人")]
    _merge_characters(acc, [CharacterCard(name="沈砚秋", role="庄园主人")])
    assert acc[0].name == "沈砚秋"
    assert "沈砚" in acc[0].aliases


def test_merge_clues_drops_single_char_and_generic_words():
    acc: list[ClueCard] = []
    _merge_clues(acc, [ClueCard(code="", name="灰"), ClueCard(code="", name="雪"), ClueCard(code="", name="染血的怀表")])
    assert [c.name for c in acc] == ["染血的怀表"]


def test_merge_clues_dedupes_same_name():
    acc: list[ClueCard] = []
    _merge_clues(acc, [ClueCard(code="", name="旧账册"), ClueCard(code="", name="旧账册")])
    assert len(acc) == 1
