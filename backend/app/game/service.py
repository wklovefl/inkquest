from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, LLMError, NotFoundError
from app.core.logging import get_logger
from app.db.cache_repo import LLMCacheRepo
from app.db.models import Act as ActRow
from app.db.models import Book
from app.db.models import Character as CharRow
from app.db.models import Clue as ClueRow
from app.db.models import DialogueTurn
from app.db.models import GameSession
from app.db.models import Memory
from app.db.models import NpcState
from app.db.models import PlayerEvidence
from app.db.models import Relation as RelRow
from app.domain.schemas import (
    Act,
    ChatResult,
    CharacterState,
    ClueCard,
    GameState,
    GraphEdge,
    GraphNode,
    GuessResult,
    TraceStep,
)
from app.game import guard
from app.game.memory import MemoryRetriever
from app.game.npc_agent import NpcAgent
from app.game.reply_text import (
    REPLY_SCHEMA,
    extract_reply,
    normalize_reply,
    sanitize_reply,
    to_first_person,
)
from app.llm.factory import build_client

log = get_logger(__name__)


def _mood(trust: int, panic: int) -> str:
    if panic >= 70:
        return "慌张"
    if panic >= 40:
        return "不安"
    if trust >= 60:
        return "松动"
    if trust <= 25:
        return "警惕"
    return "平静"


def _short_act_title(title: str) -> str:
    return (title or "").split("·")[-1].strip() or "这件事"


def build_suggestions(
    *,
    character_name: str,
    role: str = "",
    act_title: str,
    act_idx: int,
    clues: list[ClueRow],
    owned: set[str],
    relations: list[RelRow],
) -> list[str]:
    """Book/act/character-aware question chips (no hard-coded cross-book text)."""
    tips: list[str] = []

    def add(text: str) -> None:
        text = (text or "").strip()
        if text and text not in tips:
            tips.append(text)

    add("案发当时，你在哪里？")
    act_clues = [c for c in clues if c.act_idx == act_idx]
    act_clues.sort(key=lambda c: (not c.is_key, c.id))
    if act_clues:
        add(f"你见过「{act_clues[0].name}」吗？")
    else:
        add(f"关于「{_short_act_title(act_title)}」，你看到了什么？")
    rel = next((r for r in relations if character_name in (r.src, r.dst)), None)
    if rel is not None:
        other = rel.dst if rel.src == character_name else rel.src
        if other and other != character_name:
            add(f"你和{other}是什么关系？")
    role_head = (role or "").split("，")[0].split("、")[0].strip()
    add(f"你作为{role_head}，平时都做些什么？" if role_head else "你平时都负责些什么？")
    owned_names = [c.name for c in clues if c.code in owned]
    if owned_names:
        add(f"关于「{owned_names[-1]}」，你怎么解释？")
    add("你觉得这件事里谁最可疑？")
    return tips[:5]


def build_npc_world_context(
    book: Book, char: CharRow, chars: list[CharRow], relations: list[RelRow]
) -> str:
    """Public story context for an NPC: cast list, relations, background/incident.

    Only public briefing info + visible relations (act_idx <= current) are used,
    never future memories, so nothing is spoiled while the NPC stops inventing
    people like "白鸥号的船长".
    """
    briefing = book.briefing or {}
    lines: list[str] = [f"【故事】《{book.title}》", "【你认识的人物】"]
    seen: set[str] = set()
    for c in chars:
        if c.name not in seen:
            lines.append(f"- {c.name}：{c.role or '当事人'}")
            seen.add(c.name)
    for comp in briefing.get("companions") or []:
        name = comp.get("name", "")
        if name and name not in seen:
            lines.append(f"- {name}：{comp.get('role', '随行人员')}（随行）")
            seen.add(name)
    for r in relations:
        for other in (r.src, r.dst):
            if other and other not in seen:
                lines.append(f"- {other}：相关人物")
                seen.add(other)
    rel_lines: list[str] = []
    for r in relations:
        if char.name in (r.src, r.dst):
            other = r.dst if r.src == char.name else r.src
            note = getattr(r, "note", "") or ""
            rel_lines.append(f"- 你与{other}：{r.rel_type or '相识'}{f'（{note}）' if note else ''}")
    if rel_lines:
        lines.append("【你与他们的关系】")
        lines.extend(rel_lines)
    background = (briefing.get("background") or book.summary or "").strip()
    incident = (briefing.get("incident") or "").strip()
    if background:
        lines.append(f"【公开背景】{background[:180]}")
    if incident:
        lines.append(f"【公开案情】{incident[:180]}")
    return "\n".join(lines)


class GameService:
    def __init__(self, session: AsyncSession) -> None:
        self.db = session
        spec = settings_client_spec()
        self.spec = spec
        self.offline = spec.provider == "mock"
        self.client = build_client(spec, "npc", LLMCacheRepo())
        self.agent = NpcAgent(self.client, offline=self.offline)

    async def aclose(self) -> None:
        await self.client.aclose()

    # ---------- helpers ----------

    async def _session(self, session_id: int) -> GameSession:
        row = await self.db.get(GameSession, session_id)
        if row is None:
            raise NotFoundError("会话不存在")
        return row

    async def _book(self, book_id: int) -> Book:
        row = await self.db.get(Book, book_id)
        if row is None:
            raise NotFoundError("书籍不存在")
        return row

    async def _char(self, book_id: int, name: str) -> CharRow:
        row = (
            await self.db.execute(select(CharRow).where(CharRow.book_id == book_id, CharRow.name == name))
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError(f"角色不存在：{name}")
        return row

    async def _npc(self, session_id: int, name: str) -> NpcState:
        row = (
            await self.db.execute(
                select(NpcState).where(NpcState.session_id == session_id, NpcState.character_name == name)
            )
        ).scalar_one_or_none()
        if row is None:
            row = NpcState(session_id=session_id, character_name=name)
            self.db.add(row)
            await self.db.flush()
        return row

    async def _evidence_codes(self, session_id: int) -> set[str]:
        rows = (
            await self.db.execute(select(PlayerEvidence).where(PlayerEvidence.session_id == session_id))
        ).scalars().all()
        return {r.clue_code for r in rows}

    async def _clues(self, book_id: int, max_act: int | None = None) -> list[ClueRow]:
        stmt = select(ClueRow).where(ClueRow.book_id == book_id).order_by(ClueRow.id)
        if max_act is not None:
            stmt = stmt.where(ClueRow.act_idx <= max_act)
        return list((await self.db.execute(stmt)).scalars().all())

    def _to_clue(self, row: ClueRow) -> ClueCard:
        return ClueCard(
            code=row.code, name=row.name, description=row.description, room=row.room,
            act_idx=row.act_idx, is_key=row.is_key, holder=row.holder,
        )

    async def _add_evidence(self, session_id: int, code: str) -> bool:
        exists = (
            await self.db.execute(
                select(PlayerEvidence).where(
                    PlayerEvidence.session_id == session_id, PlayerEvidence.clue_code == code
                )
            )
        ).scalar_one_or_none()
        if exists:
            return False
        self.db.add(PlayerEvidence(session_id=session_id, clue_code=code))
        return True

    async def _turn(
        self, session_id: int, character: str, role: str, content: str,
        trace: list[TraceStep], act_idx: int = 1,
    ) -> None:
        self.db.add(
            DialogueTurn(
                session_id=session_id, character_name=character, role=role,
                act_idx=act_idx, content=content, trace=[t.model_dump() for t in trace],
            )
        )

    # ---------- session lifecycle ----------

    async def create_session(self, book_id: int) -> int:
        book = await self._book(book_id)
        if book.status != "READY":
            raise AppError("这本书还在编译中，请等编译完成后再开始")
        sess = GameSession(book_id=book_id, act_idx=1)
        self.db.add(sess)
        await self.db.flush()
        chars = (
            await self.db.execute(select(CharRow).where(CharRow.book_id == book_id))
        ).scalars().all()
        for i, char in enumerate(chars):
            self.db.add(
                NpcState(
                    session_id=sess.id, character_name=char.name,
                    trust=35 + (i * 7) % 25, panic=0, mood="平静", unlocked=[],
                )
            )
        await self.db.commit()
        return sess.id

    async def _act_stats(self, sess: GameSession, book: Book, chars: list, clues: list, owned: set[str]) -> dict:
        act_idx = sess.act_idx
        rows = (
            await self.db.execute(
                select(DialogueTurn).where(
                    DialogueTurn.session_id == sess.id,
                    DialogueTurn.act_idx == act_idx,
                    DialogueTurn.role == "npc",
                )
            )
        ).scalars().all()
        talked = {r.character_name for r in rows}
        names = {c.name for c in chars}
        act_clues = [c for c in clues if c.act_idx == act_idx]
        found = sum(1 for c in act_clues if c.code in owned)
        killer = (book.killer or "").strip()
        required: set[str] = set()
        if killer:
            memories = (
                await self.db.execute(
                    select(Memory).where(
                        Memory.book_id == book.id,
                        Memory.character_name == killer,
                        Memory.kind == "private",
                        Memory.clue_code.is_not(None),
                    )
                )
            ).scalars().all()
            required = {m.clue_code for m in memories if m.clue_code}
        missing = len(required - owned)
        talks = len(talked & names)
        return {
            "talked": talked & names,
            "talks": talks,
            "talk_total": len(names),
            "act_clues": found,
            "act_clue_total": len(act_clues),
            "ready": talks >= len(names) and found >= len(act_clues),
            "can_accuse": bool(killer) and (not required or missing == 0),
            "missing": missing,
        }

    async def get_state(self, session_id: int) -> GameState:
        sess = await self._session(session_id)
        book = await self._book(sess.book_id)
        acts = list(
            (
                await self.db.execute(
                    select(ActRow).where(ActRow.book_id == book.id).order_by(ActRow.idx)
                )
            ).scalars().all()
        )
        chars = list(
            (
                await self.db.execute(select(CharRow).where(CharRow.book_id == book.id))
            ).scalars().all()
        )
        states = {
            s.character_name: s
            for s in (
                await self.db.execute(select(NpcState).where(NpcState.session_id == session_id))
            ).scalars().all()
        }
        owned = await self._evidence_codes(session_id)
        all_clues = await self._clues(book.id)
        evidence = [self._to_clue(c) for c in all_clues if c.code in owned]
        relations = list(
            (
                await self.db.execute(
                    select(RelRow).where(RelRow.book_id == book.id, RelRow.act_idx <= sess.act_idx)
                )
            ).scalars().all()
        )
        current = next((a for a in acts if a.idx == sess.act_idx), None)
        stats = await self._act_stats(sess, book, chars, all_clues, owned)
        nodes = []
        for char in chars:
            st = states.get(char.name)
            nodes.append(GraphNode(id=char.name, label=char.name, trust=st.trust if st else 40))
        edges = [GraphEdge(source=r.src, target=r.dst, label=r.rel_type) for r in relations]
        return GameState(
            session_id=session_id,
            book_id=book.id,
            title=book.title,
            profile=book.profile,  # type: ignore[arg-type]
            act_idx=sess.act_idx,
            act_count=len(acts) or 1,
            act_title=current.title if current else "第一幕",
            act_goal=current.goal if current else "",
            characters=[
                CharacterState(
                    name=char.name, role=char.role, persona=char.persona,
                    trust=states[char.name].trust if char.name in states else 40,
                    panic=states[char.name].panic if char.name in states else 0,
                    mood=states[char.name].mood if char.name in states else "平静",
                    appearance=char.appearance or "",
                    portrait_url=f"/api/art/portrait/{book.id}/{quote(char.name)}.svg",
                    has_new=char.name not in stats["talked"],
                    suggestions=build_suggestions(
                        character_name=char.name,
                        role=char.role or "",
                        act_title=current.title if current else "",
                        act_idx=sess.act_idx,
                        clues=all_clues,
                        owned=owned,
                        relations=relations,
                    ),
                )
                for char in chars
            ],
            evidence=evidence,
            acts=[
                Act(
                    idx=a.idx, title=a.title, goal=a.goal, summary=a.summary,
                    scene=a.scene or "", time_of_day=a.time_of_day or "",
                )
                for a in acts
            ],
            graph_nodes=nodes,
            graph_edges=edges,
            scene_url=f"/api/art/scene/{book.id}/{sess.act_idx}.svg",
            scene=(current.scene if current else "") or "",
            time_of_day=(current.time_of_day if current else "") or "",
            act_talks=stats["talks"],
            act_talk_total=stats["talk_total"],
            act_clues=stats["act_clues"],
            act_clue_total=stats["act_clue_total"],
            act_ready=stats["ready"],
            can_accuse=stats["can_accuse"],
            accuse_missing=stats["missing"],
        )


    # ---------- gameplay ----------

    async def chat(self, session_id: int, character: str, text: str) -> ChatResult:
        text = (text or "").strip()
        if not text:
            raise AppError("先输入一句话，再去审问")
        sess = await self._session(session_id)
        book = await self._book(sess.book_id)
        char = await self._char(book.id, character)
        npc = await self._npc(session_id, character)
        owned = await self._evidence_codes(session_id)
        chars = list(
            (
                await self.db.execute(select(CharRow).where(CharRow.book_id == book.id))
            )
            .scalars()
            .all()
        )
        relations = list(
            (
                await self.db.execute(
                    select(RelRow).where(RelRow.book_id == book.id, RelRow.act_idx <= sess.act_idx)
                )
            )
            .scalars()
            .all()
        )
        world_context = build_npc_world_context(book, char, chars, relations)
        suspect_order: list[str] = []

        def add_suspect(name: str) -> None:
            if name and name != char.name and name not in suspect_order:
                suspect_order.append(name)

        for rel in relations:
            if char.name in (rel.src, rel.dst):
                add_suspect(rel.dst if rel.src == char.name else rel.src)
        for c in chars:
            add_suspect(c.name)

        hit = guard.check_input(text)
        if hit.blocked:
            reply = guard.deflection(char.name, hit.category, char.speech_style)
            trace = [
                TraceStep(step="守卫", detail=f"输入侧拦截（{hit.category}：{hit.matched}）"),
                TraceStep(step="策略", detail="不检索未来记忆，直接以人设挡回"),
            ]
            npc.panic = min(100, npc.panic + 3)
            npc.mood = _mood(npc.trust, npc.panic)
            await self._turn(session_id, character, "player", text, [], act_idx=sess.act_idx)
            await self._turn(session_id, character, "npc", reply, trace, act_idx=sess.act_idx)
            await self.db.commit()
            return ChatResult(
                reply=reply, trace=trace, trust=npc.trust, panic=npc.panic, mood=npc.mood, blocked=True
            )

        retriever = MemoryRetriever(self.db)
        visible, locked = await retriever.visible(
            book_id=book.id, character_name=character, act_idx=sess.act_idx,
            trust=npc.trust, evidence_codes=owned, query=text,
        )
        hint = None
        rows = (
            await self.db.execute(
                select(Memory).where(
                    Memory.book_id == book.id, Memory.character_name == character,
                    Memory.act_idx <= sess.act_idx, Memory.kind == "private",
                )
            )
        ).scalars().all()
        for mem in rows:
            if (mem.clue_code and mem.clue_code in owned) or npc.trust >= (mem.trust_threshold or 60):
                hint = mem.content
                break

        dt, dp = guard.trust_delta(text)
        npc.trust = max(0, min(100, npc.trust + dt))
        npc.panic = max(0, min(100, npc.panic + dp))
        try:
            reply, trace = await self.agent.reply(
                name=char.name, role=char.role, persona=char.persona, speech_style=char.speech_style,
                memories=visible, trust=npc.trust, panic=npc.panic, mood=npc.mood,
                player_text=text, secret_hint=hint, world_context=world_context,
                suspects=suspect_order,
            )
        except LLMError as exc:
            log.warning("npc model failed, fallback to template: %s", exc)
            reply = self.agent.template_reply(
                name=char.name, memories=visible, player_text=text, evidence_name=None,
                secret_hint=hint, panic=npc.panic, trust=npc.trust, suspects=suspect_order,
            )
            trace = [
                TraceStep(step="感知", detail=f"玩家对你说：{text[:40]}"),
                TraceStep(step="降级", detail=f"模型不可用，使用离线模板（{str(exc)[:40]}）"),
            ]
        trace.insert(1, TraceStep(step="记忆闸门", detail=f"锁定 {locked} 条（未满足信任/证据条件）"))

        locked_terms = [c.name for c in await self._clues(book.id) if c.act_idx > sess.act_idx]
        leak = guard.check_output(reply, locked_terms)
        if leak.blocked:
            trace.append(TraceStep(step="守卫", detail=f"输出侧拦截未解锁名词「{leak.matched}」，重写"))
            if not self.offline:
                from app.compiler.prompts import npc_system_prompt

                system = npc_system_prompt(
                    name=char.name, role=char.role, persona=char.persona, speech_style=char.speech_style,
                    memories=visible, trust=npc.trust, panic=npc.panic, mood=npc.mood,
                    world_context=world_context,
                )
                try:
                    raw = await self.client.complete(
                        f"（不要提到「{leak.matched}」或任何后面才发生的事）玩家问：{text}",
                        system=system, temperature=0.5, json_schema=REPLY_SCHEMA,
                    )
                except LLMError:
                    raw = ""
                reply = normalize_reply(sanitize_reply(extract_reply(raw)), char.name)
                if len(reply) < 6 or guard.check_output(reply, locked_terms).blocked:
                    reply = guard.deflection(char.name, "leak", char.speech_style)
            else:
                reply = guard.deflection(char.name, "leak", char.speech_style)

        npc.mood = _mood(npc.trust, npc.panic)
        new_evidence = []
        for clue in await self._clues(book.id, max_act=sess.act_idx):
            if clue.name in reply and await self._add_evidence(session_id, clue.code):
                new_evidence.append(self._to_clue(clue))
                trace.append(TraceStep(step="获得线索", detail=f"「{clue.name}」已放入证据袋"))

        await self._turn(session_id, character, "player", text, [], act_idx=sess.act_idx)
        await self._turn(session_id, character, "npc", reply, trace, act_idx=sess.act_idx)
        await self.db.commit()
        return ChatResult(
            reply=reply, trace=trace, trust=npc.trust, panic=npc.panic, mood=npc.mood,
            new_evidence=new_evidence,
        )


    async def search(self, session_id: int) -> dict:
        sess = await self._session(session_id)
        owned = await self._evidence_codes(session_id)
        pool = [c for c in await self._clues(sess.book_id, max_act=sess.act_idx) if c.code not in owned]
        if not pool:
            trace = [TraceStep(step="搜索", detail="本幕可搜之物已全部找到")]
            return {"message": "这一带已经搜遍了。试试审问角色，或推进到下一幕。", "clue": None,
                    "trace": [t.model_dump() for t in trace]}
        key_pool = [c for c in pool if c.is_key] or pool
        key_pool.sort(key=lambda c: c.id)
        clue = key_pool[0]
        await self._add_evidence(session_id, clue.code)
        await self.db.commit()
        trace = [
            TraceStep(step="搜索", detail=f"在{clue.room or '现场'}发现「{clue.name}」"),
            TraceStep(step="入袋", detail=clue.description[:60]),
        ]
        return {"message": f"你在{clue.room or '现场'}找到了「{clue.name}」",
                "clue": self._to_clue(clue).model_dump(),
                "trace": [t.model_dump() for t in trace]}

    async def show_evidence(self, session_id: int, character: str, code: str) -> ChatResult:
        sess = await self._session(session_id)
        book = await self._book(sess.book_id)
        char = await self._char(book.id, character)
        npc = await self._npc(session_id, character)
        owned = await self._evidence_codes(session_id)
        if code not in owned:
            raise AppError("你还没有这件物证")
        clue = (await self.db.execute(select(ClueRow).where(ClueRow.book_id == book.id, ClueRow.code == code))).scalar_one_or_none()
        if clue is None:
            raise NotFoundError("物证不存在")

        secrets = (
            await self.db.execute(
                select(Memory).where(
                    Memory.book_id == book.id, Memory.character_name == character,
                    Memory.kind == "private", Memory.clue_code == code, Memory.act_idx <= sess.act_idx,
                )
            )
        ).scalars().all()
        if secrets:
            npc.panic = min(100, npc.panic + 25)
            npc.trust = min(100, npc.trust + 8)
            unlocked = list(npc.unlocked or [])
            if code not in unlocked:
                unlocked.append(code)
            npc.unlocked = unlocked
            secret = to_first_person(secrets[0].content[:48].rstrip("。"), char.name)
            reply = f"“……你从哪儿找到的？”我顿了顿，“好，我承认，{secret}。”"
            trace = [
                TraceStep(step="出示证据", detail=f"「{clue.name}」命中秘密条款"),
                TraceStep(step="决策", detail="慌张 +25 / 信任 +8，解除记忆封锁"),
                TraceStep(step="守卫", detail="仅解锁当前幕内秘密，未泄露后续剧情"),
            ]
        else:
            npc.panic = min(100, npc.panic + 5)
            npc.trust = max(0, npc.trust - 3)
            reply = "“这能说明什么？谁没有几件不愿提的事。”"
            trace = [
                TraceStep(step="出示证据", detail="未命中任何秘密条款"),
                TraceStep(step="决策", detail="慌张 +5 / 信任 -3"),
            ]
        npc.mood = _mood(npc.trust, npc.panic)
        await self._turn(session_id, character, "player", f"（出示证据：{clue.name}）", [], act_idx=sess.act_idx)
        await self._turn(session_id, character, "npc", reply, trace, act_idx=sess.act_idx)
        await self.db.commit()
        return ChatResult(reply=reply, trace=trace, trust=npc.trust, panic=npc.panic, mood=npc.mood)

    async def advance(self, session_id: int) -> GameState:
        sess = await self._session(session_id)
        book = await self._book(sess.book_id)
        acts = (
            await self.db.execute(
                select(ActRow).where(ActRow.book_id == sess.book_id).order_by(ActRow.idx)
            )
        ).scalars().all()
        if sess.act_idx >= len(acts):
            raise AppError("已经是最后一幕了，可以指认真凶")

        chars = list(
            (await self.db.execute(select(CharRow).where(CharRow.book_id == book.id))).scalars().all()
        )
        clues = await self._clues(book.id)
        owned = await self._evidence_codes(session_id)
        stats = await self._act_stats(sess, book, chars, clues, owned)
        if not stats["ready"]:
            parts: list[str] = []
            missing_talk = stats["talk_total"] - stats["talks"]
            missing_clue = stats["act_clue_total"] - stats["act_clues"]
            if missing_talk:
                parts.append(f"还有 {missing_talk} 位角色没有交谈")
            if missing_clue:
                parts.append(f"还有 {missing_clue} 件物证没有找到")
            raise AppError("本幕尚未完成：" + "，".join(parts))

        sess.act_idx += 1
        sess.updated_at = datetime.utcnow()
        await self.db.commit()
        return await self.get_state(session_id)

    async def guess(self, session_id: int, name: str) -> GuessResult:
        sess = await self._session(session_id)
        book = await self._book(sess.book_id)
        killer = (book.killer or "").strip()
        if not killer:
            return GuessResult(
                correct=False, answer="", message="这本书没有收录标准答案，你可以自己写下推理结论。",
                trace=[TraceStep(step="判定", detail="缺少 truth 字段")],
            )

        owned = await self._evidence_codes(session_id)
        memories = (
            await self.db.execute(
                select(Memory).where(
                    Memory.book_id == book.id,
                    Memory.character_name == killer,
                    Memory.kind == "private",
                    Memory.clue_code.is_not(None),
                )
            )
        ).scalars().all()
        required = {m.clue_code for m in memories if m.clue_code}
        missing = len(required - owned)
        if required and missing:
            return GuessResult(
                correct=False, answer="", locked=True,
                message=f"证据不足：还需要 {missing} 件与凶手直接相关的物证。先搜证、审问，或向角色出示证据。",
                trace=[
                    TraceStep(step="指认", detail=f"你指认：{name}"),
                    TraceStep(step="门槛", detail=f"关键物证缺少 {missing} 件，暂不判定"),
                ],
            )

        correct = name.strip() == killer
        trace = [
            TraceStep(step="指认", detail=f"你指认：{name}"),
            TraceStep(step="判定", detail="正确" if correct else "错误"),
        ]
        if correct:
            sess.status = "solved"
            await self.db.commit()
            trace.append(TraceStep(step="结局", detail="案件已解开，可选择继续或结束剧本"))
        return GuessResult(
            correct=correct,
            answer=killer,
            message=("推理正确！" if correct else "推理错误。") + (f" {book.solution}" if book.solution else ""),
            trace=trace,
        )


def settings_client_spec():
    from app.core.config import settings

    return settings.resolve_llm()
