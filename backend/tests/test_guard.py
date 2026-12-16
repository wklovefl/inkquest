import asyncio
from types import SimpleNamespace

from app.compiler.prompts import npc_system_prompt
from app.game import guard
from app.game.npc_agent import NpcAgent, extract_reply, normalize_reply, sanitize_reply
from app.game.service import build_npc_world_context
from app.llm.mock import MockClient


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
    assert "严伯" not in text
    assert "我" in text
    assert "凶手" not in text


def test_sanitize_reply_rejects_prompt_recitation():
    raw = (
        "这是一个直接要求我透露所有知道的事情的请求。回顾我的人设：我是陈默，白鸥号大副。"
        "根据规则：\n- 我只知道上面列出的事\n- 输出格式：只输出“你：”后面的台词\n- 不可违反的规则"
    )
    assert sanitize_reply(raw) == ""


def test_normalize_reply_forces_first_person():
    assert (
        normalize_reply("老周避开了你的视线：“雾起时老周在擦灯罩，白鸥号本应十点进港。”", "老周")
        == "雾起时我在擦灯罩，白鸥号本应十点进港。"
    )
    assert normalize_reply("老周说：“我昨晚在灯塔。”", "老周") == "我昨晚在灯塔。"
    assert normalize_reply("“我在厨房。”", "阿棠") == "我在厨房。"


def test_offline_reply_is_first_person():
    agent = NpcAgent(MockClient(), offline=True)
    text, _ = asyncio.run(
        agent.reply(
            name="老周",
            role="灯塔看守",
            persona="寡言",
            speech_style="简短",
            memories=["老周把灯塔调暗了一格", "我的身份是灯塔看守"],
            trust=40,
            panic=0,
            mood="平静",
            player_text="案发当时，你在哪里？",
        )
    )
    assert "老周" not in text
    assert "我" in text
    assert "岛上" not in text


def test_extract_reply_from_json():
    assert extract_reply('{"reply": "我在码头卸货。"}') == "我在码头卸货。"
    assert extract_reply("我在码头卸货。") == "我在码头卸货。"


class _JsonLLM:
    model = "fake"
    provider = "fake"

    async def complete(self, prompt, **kwargs):  # noqa: ANN001
        assert kwargs.get("json_schema") is not None
        return '{"reply": "老周避开了你的视线：“雾起时老周在擦灯罩。”"}'

    async def aclose(self) -> None:
        return None


def test_model_reply_json_is_normalized_to_first_person():
    agent = NpcAgent(_JsonLLM(), offline=False)
    text, trace = asyncio.run(
        agent.reply(
            name="老周",
            role="灯塔看守",
            persona="寡言",
            speech_style="简短",
            memories=["老周在擦灯罩"],
            trust=35,
            panic=0,
            mood="平静",
            player_text="案发当时，你在哪里？",
        )
    )
    assert text == "雾起时我在擦灯罩。"
    assert any(t.step == "生成" for t in trace)


def test_world_context_lists_cast_and_relations():
    book = SimpleNamespace(
        title="雾港三封信",
        summary="",
        briefing={
            "companions": [{"name": "老许", "role": "港口警员"}],
            "background": "白鸥号常年在雾港走私药品",
            "incident": "白老板死在第三仓库",
        },
    )
    chars = [
        SimpleNamespace(name="老周", role="灯塔看守"),
        SimpleNamespace(name="林素", role="报关员"),
        SimpleNamespace(name="陈默", role="白鸥号大副"),
    ]
    rels = [
        SimpleNamespace(src="老周", dst="白老板", rel_type="旧怨", note=""),
        SimpleNamespace(src="林素", dst="白老板", rel_type="胁迫", note=""),
    ]
    ctx = build_npc_world_context(book, chars[0], chars, rels)
    assert "老周" in ctx and "林素" in ctx and "白鸥号大副" in ctx and "老许" in ctx
    assert "你与白老板：旧怨" in ctx
    assert "白鸥号常年在雾港走私药品" in ctx


def test_offline_suspicion_names_a_cast_member():
    agent = NpcAgent(MockClient(), offline=True)
    text, _ = asyncio.run(
        agent.reply(
            name="老周",
            role="灯塔看守",
            persona="寡言",
            speech_style="简短",
            memories=["我的身份是灯塔看守"],
            trust=35,
            panic=0,
            mood="平静",
            player_text="你觉得这件事里谁最可疑？",
            suspects=["林素", "陈默"],
        )
    )
    assert any(name in text for name in ("林素", "陈默"))
    assert "我" in text


def test_sanitize_reply_keeps_short_answer_without_pronoun():
    assert sanitize_reply("老许最近总在码头转悠。") == "老许最近总在码头转悠。"


def test_npc_prompt_injects_world_context():
    prompt = npc_system_prompt(
        name="老周",
        role="灯塔看守",
        persona="寡言",
        speech_style="简短",
        memories=["雾起时老周在擦灯罩"],
        trust=35,
        panic=0,
        mood="平静",
        world_context="【你认识的人物】\n- 林素：报关员",
    )
    assert "林素：报关员" in prompt
    assert "雾起时我在擦灯罩" in prompt
    assert "不要编造新名字" in prompt
