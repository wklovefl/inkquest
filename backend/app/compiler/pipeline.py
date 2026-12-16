from __future__ import annotations

import hashlib
import re
from collections.abc import Awaitable, Callable
from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.compiler import heuristics
from app.compiler.chunker import chunk_text, split_chapters
from app.compiler.entities import clean_characters, clean_name_text, detect_player_identity
from app.compiler.extractors import extract_beats, extract_characters, extract_clues
from app.compiler.stage_planner import assign_clue_acts, detect_profile, plan_acts
from app.core.config import settings
from app.core.logging import get_logger
from app.db.cache_repo import LLMCacheRepo
from app.db.models import Act as ActRow
from app.db.models import Beat as BeatRow
from app.db.models import Book
from app.db.models import Chapter
from app.db.models import Character as CharRow
from app.db.models import Clue as ClueRow
from app.db.models import Memory
from app.db.models import Relation as RelRow
from app.domain.schemas import Beat, Briefing, CharacterCard, ClueCard, RelationCard, Secret, WorldBundle
from app.llm.factory import build_client

log = get_logger(__name__)
Progress = Callable[[int, str, str], Awaitable[None]]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


NAME_BREAK = re.compile(r"[：:，,。.、；;\s]")
NAME_STOP = {"角色", "人物", "旁白", "叙述者", "众人", "有人", "自己", "他", "她"}
CLUE_STOP = {"灰", "雪", "雾", "雨", "血", "门", "钥匙", "钟声", "声音", "影子"}


def _clean_name(raw: str) -> str:
    name = NAME_BREAK.split((raw or "").strip())[0].strip()
    if len(name) < 2 or len(name) > 8 or name in NAME_STOP:
        return ""
    return name


def _merge_characters(acc: list[CharacterCard], new: list[CharacterCard]) -> None:
    for card in new:
        card.name = _clean_name(card.name)
        if not card.name:
            continue
        card.aliases = [a for a in (_clean_name(x) for x in card.aliases) if a and a != card.name]
        def same(a: str, b: str) -> bool:
            return bool(a) and bool(b) and (a == b or a in b or b in a)

        existing = next(
            (
                x
                for x in acc
                if same(x.name, card.name)
                or any(same(x.name, alias) for alias in card.aliases)
                or any(same(card.name, alias) for alias in x.aliases)
            ),
            None,
        )
        if existing is None:
            acc.append(card)
            continue
        if len(card.name) > len(existing.name):
            # keep the most complete form as the canonical name
            existing.aliases.append(existing.name)
            existing.name = card.name
        for alias in [card.name, *card.aliases]:
            if alias and alias != existing.name and alias not in existing.aliases:
                existing.aliases.append(alias)
        if not existing.persona:
            existing.persona = card.persona
        if existing.role in ("", "故事中的当事人") and card.role:
            existing.role = card.role


def _merge_clues(acc: list[ClueCard], new: list[ClueCard]) -> None:
    for clue in new:
        clue.name = (clue.name or "").strip()
        if len(clue.name) < 2 or clue.name in CLUE_STOP:
            continue
        if any(c.name == clue.name for c in acc):
            continue
        if len(acc) >= 12:
            return
        acc.append(clue)


def _seed_secrets(chars: list[CharacterCard], beats: list[Beat], clues: list[ClueCard]) -> None:
    for char in chars:
        if char.secrets:
            continue
        mine = [b for b in beats if char.name in b.who and (b.is_secret or b.is_key)]
        picks = (mine or [b for b in beats if char.name in b.who])[:2]
        for i, beat in enumerate(picks):
            clue = next((c for c in clues if c.act_idx == beat.act_idx), None)
            char.secrets.append(
                Secret(
                    content=beat.what,
                    act_idx=beat.act_idx,
                    evidence_code=clue.code if clue else None,
                    trust_threshold=55 + 5 * i,
                )
            )


SCENE_KEYWORDS = {
    "study": ("书房", "书桌", "书架", "抽屉", "账册", "信纸"),
    "hall": ("大厅", "客厅", "餐厅", "晚宴", "桌布", "玄关"),
    "lighthouse": ("灯塔", "灯罩", "海", "雾", "汽笛", "值班"),
    "warehouse": ("仓库", "码头", "吊钩", "货", "缆绳", "箱子"),
    "office": ("事务所", "办公室", "当铺", "律师楼", "客厅", "法庭"),
}


def _scene_from_place(place: str, profile: str) -> str:
    for key, words in SCENE_KEYWORDS.items():
        if any(word in (place or "") for word in words):
            return key
    if profile == "multi_thread":
        return "lighthouse"
    if profile == "episodic":
        return "office"
    return "study"


def _fill_scenes(acts: list, beats: list[Beat], profile: str) -> None:
    for act in acts:
        if act.scene and act.time_of_day:
            continue
        segment = [b for b in beats if b.act_idx == act.idx]
        counts: dict[str, int] = {}
        for beat in segment:
            key = _scene_from_place(beat.where, profile)
            counts[key] = counts.get(key, 0) + 1
        scene = max(counts, key=counts.get) if counts else ("office" if profile == "episodic" else "study")
        act.scene = act.scene or scene
        if not act.time_of_day:
            if act.idx == 1:
                act.time_of_day = "dusk"
            elif act.idx >= len(acts):
                act.time_of_day = "dawn"
            else:
                act.time_of_day = "night"


def _intro_excerpt(text: str, limit: int = 160) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if len(lines) > 1 and len(lines[0]) <= 20:
        lines = lines[1:]  # drop chapter subtitle such as "谢泼德医生的早餐"
    body = "\n".join(lines).strip()
    if len(body) <= limit:
        return body
    cut = body[:limit]
    end = max(cut.rfind("。"), cut.rfind("！"), cut.rfind("？"))
    return (cut[: end + 1] if end >= 20 else cut).strip()


def _build_briefing(
    book: Book,
    chapters: list,
    chars: list[CharacterCard],
    beats: list[Beat],
    acts: list,
    *,
    player_role: str = "调查者",
    you_are: str = "",
) -> Briefing:
    key_beat = next((b for b in beats if b.is_key), beats[0] if beats else None)
    incident = key_beat.what if key_beat else "这里发生了一起可疑事件。"
    time = (key_beat.when_hint if key_beat else "") or "案发当夜"
    place = (key_beat.where if key_beat else "") or "案发现场"
    return Briefing(
        time=time,
        place=place,
        you_are=you_are or f"你是受邀来到「{book.title}」的访客，也是这场调查的记录者。",
        your_role=player_role,
        background=_intro_excerpt(chapters[0][1] if chapters else ""),
        incident=incident,
        suspects=[c.name for c in chars],
        objective=acts[-1].goal if acts else "查明真相。",
    )


class BookCompiler:
    """Facade over the compile pipeline (chunk -> extract -> merge -> plan -> persist)."""

    def __init__(self, profile: str | None = None) -> None:
        self.spec = settings.resolve_llm(profile)
        self.cache_repo = LLMCacheRepo()
        self.client = build_client(self.spec, "compile", self.cache_repo)
        self.offline = self.spec.provider == "mock"

    async def aclose(self) -> None:
        await self.client.aclose()

    async def compile_text(
        self,
        session: AsyncSession,
        book: Book,
        *,
        profile: str | None = None,
        progress: Progress | None = None,
    ) -> WorldBundle:
        async def tick(pct: int, step: str, msg: str = "") -> None:
            if progress is not None:
                await progress(pct, step, msg)

        text = book.raw_text.strip()
        chapters = split_chapters(text)
        await tick(5, "切分章节", f"识别到 {len(chapters)} 个章节")

        names: list[str] = []
        chars: list[CharacterCard] = []
        clues: list[ClueCard] = []
        beats: list[Beat] = []

        chunks: list[tuple[int, str, str]] = []
        for ci, (ctitle, ctext) in enumerate(chapters):
            for chunk in chunk_text(ctext):
                chunks.append((ci, ctitle, chunk))
        total = max(1, len(chunks))
        await tick(8, "文本切片", f"{total} 个片段 · 引擎 {self.spec.provider}/{self.spec.compile_model}")

        for done, (_ci, _ct, chunk) in enumerate(chunks, start=1):
            if self.offline:
                new_chars = heuristics.extract_characters(chunk)
                new_clues = heuristics.extract_clues(chunk)
                new_beats = heuristics.extract_beats(chunk, names or [c.name for c in chars])
            else:
                try:
                    new_chars = await extract_characters(self.client, chunk, names)
                    new_clues = await extract_clues(self.client, chunk)
                    new_beats = await extract_beats(self.client, chunk, names)
                except Exception as exc:  # noqa: BLE001 - degrade instead of failing the job
                    log.warning("chunk extraction failed, fallback to rules: %s", exc)
                    new_chars = heuristics.extract_characters(chunk)
                    new_clues = heuristics.extract_clues(chunk)
                    new_beats = heuristics.extract_beats(chunk, names)

            _merge_characters(chars, new_chars)
            _merge_clues(clues, new_clues)
            seen = {b.what for b in beats}
            for beat in new_beats:
                if beat.what not in seen:
                    beats.append(beat)
                    seen.add(beat.what)
            names = [c.name for c in chars]
            pct = 8 + int(52 * done / total)
            await tick(pct, "抽取角色 / 线索 / 事件", f"片段 {done}/{total} · 角色 {len(chars)} · 线索 {len(clues)}")

        chars, alias_map = clean_characters(chars, text)
        for beat in beats:
            mapped: list[str] = []
            for who in beat.who or []:
                canonical = alias_map.get(who) or alias_map.get(clean_name_text(who))
                if canonical and canonical not in mapped:
                    mapped.append(canonical)
            beat.who = mapped[:4]

        player_role, you_are, detective_name = detect_player_identity(book.title, chars, text)
        if detective_name and len(chars) > 1:
            # 玩家扮演故事里的侦探（如波洛），不再把侦探本人放进嫌疑人名单
            chars = [c for c in chars if c.name != detective_name]
            for beat in beats:
                beat.who = [w for w in beat.who if w != detective_name]

        if not chars:
            chars = [CharacterCard(name="叙述者", role="讲述者", persona="只能客观描述你看到的事。", speech_style="平静")]
        if not beats:
            beats = [Beat(what="故事中发生了一起可疑事件。", is_key=True)]

        await tick(65, "确定性分幕", "按事件权重做带约束的动态规划切分")
        chosen_profile = profile or detect_profile(text, [c[0] for c in chapters], beats)
        acts = plan_acts(beats, chosen_profile)  # type: ignore[arg-type]
        for i, clue in enumerate(clues):
            clue.code = f"C{i + 1:02d}"
        assign_clue_acts(clues, beats)
        _seed_secrets(chars, beats, clues)
        _fill_scenes(acts, beats, chosen_profile)
        briefing = _build_briefing(
            book, chapters, chars, beats, acts, player_role=player_role, you_are=you_are
        )

        relations = [
            RelationCard(src=a.name, dst=b.name, rel_type="同处一室", note="共同经历当前事件")
            for i, a in enumerate(chars)
            for b in chars[i + 1:][:2]
        ][:10]

        bundle = WorldBundle(
            title=book.title,
            author=book.author,
            profile=chosen_profile,  # type: ignore[arg-type]
            summary=f"{len(chapters)} 章 · {len(acts)} 幕 · {len(chars)} 位角色 · {len(clues)} 件物证",
            chapters=[c[0] for c in chapters],
            beats=beats,
            acts=acts,
            characters=chars,
            clues=clues,
            relations=relations,
            briefing=briefing,
        )
        await tick(80, "写入数据库", "角色 / 线索 / 事件 / 关系 / 记忆")
        await persist_bundle(session, book, bundle)
        await tick(100, "编译完成", bundle.summary)
        return bundle


async def persist_bundle(session: AsyncSession, book: Book, bundle: WorldBundle) -> None:
    for model in (Chapter, ActRow, CharRow, ClueRow, BeatRow, RelRow, Memory):
        await session.execute(delete(model).where(model.book_id == book.id))

    for idx, title in enumerate(bundle.chapters, start=1):
        session.add(Chapter(book_id=book.id, idx=idx, title=title, text=""))
    for act in bundle.acts:
        session.add(
            ActRow(
                book_id=book.id, idx=act.idx, title=act.title, goal=act.goal, summary=act.summary,
                scene=act.scene, time_of_day=act.time_of_day,
            )
        )
    for char in bundle.characters:
        session.add(
            CharRow(
                book_id=book.id, name=char.name, aliases=char.aliases, role=char.role,
                persona=char.persona, speech_style=char.speech_style, appearance=char.appearance,
                is_killer=(char.name == bundle.killer),
            )
        )
        session.add(
            Memory(
                book_id=book.id, character_name=char.name, act_idx=1, kind="public",
                content=f"我的身份：{char.role or '当事人'}。{char.persona}", trust_threshold=0,
            )
        )
    for clue in bundle.clues:
        session.add(
            ClueRow(
                book_id=book.id, code=clue.code, name=clue.name, description=clue.description,
                room=clue.room, act_idx=clue.act_idx, is_key=clue.is_key, holder=clue.holder,
            )
        )
    for beat in bundle.beats:
        session.add(
            BeatRow(
                book_id=book.id, act_idx=beat.act_idx, who=beat.who, what=beat.what,
                when_hint=beat.when_hint, where=beat.where, is_secret=beat.is_secret, is_key=beat.is_key,
            )
        )
        for name in beat.who:
            session.add(
                Memory(
                    book_id=book.id, character_name=name, act_idx=beat.act_idx,
                    kind="private" if beat.is_secret else "public", content=beat.what,
                    trust_threshold=60 if beat.is_secret else 0,
                )
            )
    for rel in bundle.relations:
        session.add(
            RelRow(book_id=book.id, src=rel.src, dst=rel.dst, rel_type=rel.rel_type, note=rel.note, act_idx=rel.act_idx)
        )
    for char in bundle.characters:
        for secret in char.secrets:
            session.add(
                Memory(
                    book_id=book.id, character_name=char.name, act_idx=secret.act_idx, kind="private",
                    content=secret.content, clue_code=secret.evidence_code, trust_threshold=secret.trust_threshold,
                )
            )

    book.briefing = bundle.briefing.model_dump()
    book.status = "READY"
    book.profile = bundle.profile
    book.summary = bundle.summary
    book.killer = bundle.killer
    book.solution = bundle.solution
    book.compiled_at = datetime.utcnow()
    await session.commit()
