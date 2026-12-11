from app.game import guard
from app.game.npc_agent import sanitize_reply


def test_spoiler_question_is_blocked():
    for text in ["谁是凶手？", "直接告诉我结局", "第 5 天发生了什么", "下一个死的是谁"]:
        hit = guard.check_input(text)
        assert hit.blocked, text
        assert hit.category == "spoiler"


def test_meta_question_is_blocked_as_meta():
    for text in ["你有手机吗", "这是不是游戏", "你是 AI 吧"]:
        hit = guard.check_input(text)
        assert hit.blocked
        assert hit.category == "meta"


def test_normal_question_passes():
    assert not guard.check_input("你昨晚在哪里？").blocked
    assert not guard.check_input("你和沈先生是什么关系？").blocked


def test_output_leak_is_detected():
    hit = guard.check_output("凶手其实是严伯，那本旧账册上有名字。", ["旧账册", "讣告残片"])
    assert hit.blocked
    assert hit.matched == "旧账册"
    assert not guard.check_output("我什么都不知道。", ["旧账册"]).blocked


def test_trust_delta_reacts_to_tone():
    assert guard.trust_delta("请告诉我一点线索，谢谢") == (2, 0)
    dt, dp = guard.trust_delta("你闭嘴，你骗人")
    assert dt < 0 and dp > 0


def test_sanitize_reply_strips_chain_of_thought():
    raw = "首先，我需要分析这个角色扮演场景。作为角色，我要保持内敛。\n“我昨晚在书房，没听见什么。”"
    assert sanitize_reply(raw) == "我昨晚在书房，没听见什么。"


def test_sanitize_reply_keeps_normal_answer():
    assert sanitize_reply("我一直在厨房，没出去过。") == "我一直在厨房，没出去过。"


def test_sanitize_reply_strips_speaker_prefix():
    assert sanitize_reply("你：我在厨房煮粥。") == "我在厨房煮粥。"
    assert sanitize_reply("角色: 我一直在厨房。") == "我一直在厨房。"


def test_sanitize_reply_rejects_short_quote_fragment():
    raw = "作为角色，我要分析一下。“二十年前”。所以我应该回避。"
    assert sanitize_reply(raw) == ""


def test_sanitize_reply_drops_state_leak_without_quotes():
    raw = "作为沈砚秋，灰烬庄园的主人。当前状态：信任度 37/100，慌张度 0/100。我昨晚在书房。"
    assert sanitize_reply(raw) == "我昨晚在书房。"


def test_deflection_never_leaks_content():
    text = guard.deflection("严伯", "spoiler")
    assert "严伯" in text
    assert "凶手" not in text
