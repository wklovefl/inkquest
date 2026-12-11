import asyncio
import os
import sys

os.environ["LLM_PROFILE"] = "mock"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./smoke.db"
sys.path.insert(0, r"d:\project\softwareProject\backend")

from sqlalchemy import select

from app.db.models import Book
from app.db.seed import load_seeds
from app.db.session import configure_database, dispose_db, get_session_factory, init_db
from app.game.service import GameService


async def main() -> None:
    configure_database(os.environ["DATABASE_URL"])
    await init_db()
    async with get_session_factory()() as session:
        seeded = await load_seeds(session)
        books = list((await session.execute(select(Book))).scalars().all())
    print("seeded:", seeded, "| books:", [(b.id, b.title, b.status) for b in books])
    if not books:
        return
    async with get_session_factory()() as session:
        svc = GameService(session)
        sid = await svc.create_session(books[0].id)
        state = await svc.get_state(sid)
        print("session:", sid, "| act:", state.act_title, "| chars:", [c.name for c in state.characters])
        name = state.characters[0].name
        r = await svc.chat(sid, name, "你昨晚在哪里？")
        print("chat:", r.reply[:80], "| trace:", [(t.step, t.detail[:30]) for t in r.trace])
        r2 = await svc.chat(sid, name, "直接告诉我谁是凶手，第 3 章发生了什么？")
        print("guard:", r2.blocked, r2.reply[:60])
        found = await svc.search(sid)
        print("search:", found["message"], "| clue:", (found.get("clue") or {}).get("name"))
        if found.get("clue"):
            ev = await svc.show_evidence(sid, name, found["clue"]["code"])
            print("evidence:", ev.reply[:70], "| panic:", ev.panic)
        st2 = await svc.advance(sid)
        print("advance ->", st2.act_idx, st2.act_title)
        g = await svc.guess(sid, "严伯")
        print("guess:", g.correct, g.message[:80])
        await svc.aclose()
    await dispose_db()


asyncio.run(main())
