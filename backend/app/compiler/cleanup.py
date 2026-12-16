"""Fast cleanup for already-compiled books (no LLM calls).

Applies the same deterministic character filter/merge as compilation, updates
the briefing (detective identity), beats, memories and relations in place.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compiler.chunker import split_chapters
from app.compiler.entities import clean_characters, clean_name_text, detect_player_identity
from app.compiler.pipeline import _intro_excerpt
from app.db.models import Act as ActRow
from app.db.models import Beat as BeatRow
from app.db.models import Book
from app.db.models import Character as CharRow
from app.db.models import Clue as ClueRow
from app.db.models import DialogueTurn
from app.db.models import GameSession
from app.db.models import Memory
from app.db.models import NpcState
from app.db.models import Relation as RelRow
from app.domain.schemas import CharacterCard


async def cleanup_book_characters(session: AsyncSession, book: Book) -> dict:
    rows = list(
        (
            await session.execute(
                select(CharRow).where(CharRow.book_id == book.id).order_by(CharRow.id)
            )
        )
        .scalars()
        .all()
    )
    if not rows:
        return {"before": 0, "after": 0, "removed": [], "detective": "", "changed": False}

    cards = [
        CharacterCard(
            name=row.name,
            aliases=list(row.aliases or []),
            role=row.role or "",
            persona=row.persona or "",
            speech_style=row.speech_style or "",
            appearance=row.appearance or "",
        )
        for row in rows
    ]
    raw = book.raw_text or ""
    clean, alias_map = clean_characters(cards, raw)
    if not clean:
        return {"before": len(rows), "after": len(rows), "removed": [], "detective": "", "changed": False}

    player_role, you_are, detective = detect_player_identity(book.title, clean, raw)
    previous = book.briefing or {}
    if not detective and previous.get("your_role") in ("侦探", "探长", "警探", "调查员"):
        # 侦探人物在前一次清洗中已经移出；保留原来的具体身份文案（如“侦探赫尔克里·波洛”）
        player_role = previous.get("your_role") or player_role
        if previous.get("you_are"):
            you_are = previous["you_are"]
    if detective and len(clean) > 1:
        clean = [c for c in clean if c.name != detective]
    kept = {c.name for c in clean}
    row_by_name = {row.name: row for row in rows}
    for card in clean:
        row = row_by_name.get(card.name)
        if row is not None:
            row.aliases = card.aliases
            row.role = card.role
            row.persona = card.persona
            row.speech_style = card.speech_style

    dropped = {row.name for row in rows} - kept
    session_ids = select(GameSession.id).where(GameSession.book_id == book.id)
    if dropped:
        await session.execute(
            delete(Memory).where(Memory.book_id == book.id, Memory.character_name.in_(dropped))
        )
        await session.execute(
            delete(NpcState).where(
                NpcState.character_name.in_(dropped), NpcState.session_id.in_(session_ids)
            )
        )
        await session.execute(
            delete(DialogueTurn).where(
                DialogueTurn.character_name.in_(dropped),
                DialogueTurn.session_id.in_(session_ids),
            )
        )
        await session.execute(
            delete(CharRow).where(CharRow.book_id == book.id, CharRow.name.in_(dropped))
        )

    beats = list(
        (await session.execute(select(BeatRow).where(BeatRow.book_id == book.id))).scalars().all()
    )
    for beat in beats:
        mapped: list[str] = []
        for who in beat.who or []:
            canonical = alias_map.get(who) or alias_map.get(clean_name_text(who))
            if canonical in kept and canonical not in mapped:
                mapped.append(canonical)
        beat.who = mapped[:4]

    alias_only = {k: v for k, v in alias_map.items() if k not in kept and v in kept}
    if alias_only:
        memories = list(
            (await session.execute(select(Memory).where(Memory.book_id == book.id))).scalars().all()
        )
        for memory in memories:
            if memory.character_name in alias_only:
                memory.character_name = alias_only[memory.character_name]

    await session.execute(delete(RelRow).where(RelRow.book_id == book.id))
    relations = [
        RelRow(
            book_id=book.id, src=a.name, dst=b.name, rel_type="同处一室",
            note="共同经历当前事件", act_idx=1,
        )
        for i, a in enumerate(clean)
        for b in clean[i + 1:][:2]
    ][:10]
    session.add_all(relations)

    chapters = split_chapters(raw)
    act_count = len(
        (await session.execute(select(ActRow).where(ActRow.book_id == book.id))).scalars().all()
    )
    clue_count = len(
        (await session.execute(select(ClueRow).where(ClueRow.book_id == book.id))).scalars().all()
    )
    key_beat = next((b for b in beats if b.is_key), beats[0] if beats else None)
    briefing = dict(book.briefing or {})
    briefing.update(
        {
            "time": (key_beat.when_hint if key_beat else "") or briefing.get("time") or "案发当夜",
            "place": (key_beat.where if key_beat else "") or briefing.get("place") or "案发现场",
            "you_are": you_are,
            "your_role": player_role,
            "background": _intro_excerpt(chapters[0][1] if chapters else ""),
            "suspects": [c.name for c in clean],
        }
    )
    book.briefing = briefing
    book.summary = f"{len(chapters)} 章 · {act_count} 幕 · {len(clean)} 位角色 · {clue_count} 件物证"
    await session.commit()
    return {
        "before": len(rows),
        "after": len(clean),
        "removed": sorted(dropped),
        "detective": detective,
        "your_role": player_role,
        "summary": book.summary,
        "changed": True,
    }
