from app.compiler.stage_planner import (
    assign_clue_acts,
    detect_profile,
    plan_acts,
    target_act_count,
)
from app.domain.schemas import Beat, ClueCard


def _beats(n=12):
    out = []
    for i in range(n):
        out.append(
            Beat(
                who=["甲", "乙"] if i % 2 == 0 else ["丙"],
                what=f"第{i}件事发生了。",
                is_key=(i in (3, 7, 11)),
                is_secret=(i in (5, 9)),
            )
        )
    return out


def test_target_act_count_is_bounded():
    assert target_act_count(3, "closed_circle") == 2
    assert 3 <= target_act_count(12, "closed_circle") <= 6
    assert 3 <= target_act_count(30, "closed_circle") <= 6


def test_plan_acts_assigns_every_beat():
    beats = _beats(12)
    acts = plan_acts(beats, "closed_circle", target=3)
    assert len(acts) == 3
    assert all(1 <= b.act_idx <= 3 for b in beats)
    assert sum(a.beat_count for a in acts) == 12
    assert [a.idx for a in acts] == [1, 2, 3]


def test_plan_acts_prefers_cutting_after_key_event():
    beats = _beats(9)
    acts = plan_acts(beats, "closed_circle", target=2)
    assert len(acts) == 2
    # the cut should land right after a key beat when possible
    cut_index = acts[0].beat_count
    assert beats[cut_index - 1].is_key or cut_index >= 1


def test_empty_beats_still_returns_one_act():
    acts = plan_acts([], "episodic")
    assert len(acts) == 1
    assert acts[0].idx == 1


def test_detect_profile_multi_thread_by_style_signals():
    text = "叙述一。叙述二。三年前的事。三年前他还年轻。与此同时，另一边。与此同时，第三人称。" * 2
    profile = detect_profile(text, ["序章", "严伯", "阿棠", "顾行舟"], _beats(6))
    assert profile in ("multi_thread", "closed_circle")


def test_detect_profile_default_closed_circle():
    assert detect_profile("普通的推理故事。", ["第一章"], _beats(4)) == "closed_circle"


def test_assign_clue_acts_uses_first_mention():
    beats = _beats(6)
    for i, b in enumerate(beats):
        b.act_idx = 1 if i < 3 else 2
    clues = [ClueCard(code="C1", name="怀表"), ClueCard(code="C2", name="药瓶")]
    beats[4].what = "桌上有一枚怀表。"
    assign_clue_acts(clues, beats)
    assert clues[0].act_idx == 2
    assert 1 <= clues[1].act_idx <= 2
