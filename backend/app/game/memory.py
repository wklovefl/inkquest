from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Memory


class MemoryRetriever:
    """Three-gate memory access: act lock, evidence gate, trust gate."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def visible(
        self,
        *,
        book_id: int,
        character_name: str,
        act_idx: int,
        trust: int,
        evidence_codes: set[str],
        query: str = "",
        limit: int = 12,
    ) -> tuple[list[str], int]:
        stmt = select(Memory).where(
            Memory.book_id == book_id,
            Memory.character_name == character_name,
            Memory.act_idx <= act_idx,  # physical spoiler isolation
        )
        rows = list((await self.session.execute(stmt)).scalars().all())

        visible: list[str] = []
        locked = 0
        for mem in rows:
            if mem.kind == "private":
                evidence_ok = bool(mem.clue_code and mem.clue_code in evidence_codes)
                trust_ok = trust >= (mem.trust_threshold or 60)
                if not (evidence_ok or trust_ok):
                    locked += 1
                    continue
            visible.append(mem.content)

        if query:
            words = [w for w in _tokens(query) if len(w) >= 2]

            def score(text: str) -> int:
                return sum(1 for w in words if w in text)

            visible.sort(key=score, reverse=True)

        return visible[:limit], locked


def _tokens(text: str) -> list[str]:
    # tiny tokenizer: Chinese bigrams + latin words, no extra dependency
    out: list[str] = []
    buf: list[str] = []
    for ch in text:
        if "\u4e00" <= ch <= "\u9fff":
            buf.append(ch)
        else:
            if len(buf) >= 2:
                out.extend("".join(buf[i:i + 2]) for i in range(len(buf) - 1))
            buf = []
    if len(buf) >= 2:
        out.extend("".join(buf[i:i + 2]) for i in range(len(buf) - 1))
    out.extend(w for w in text.split() if w.isascii() and w.isalnum())
    return out
