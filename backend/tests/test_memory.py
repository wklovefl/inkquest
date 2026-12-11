from app.db.models import Book, Memory
from app.game.memory import MemoryRetriever


async def _seed_memories(factory) -> int:
    async with factory() as session:
        book = Book(title="记忆测试", source_hash="mem-test")
        session.add(book)
        await session.flush()
        session.add_all(
            [
                Memory(book_id=book.id, character_name="甲", act_idx=1, kind="public", content="幕一公开的事"),
                Memory(book_id=book.id, character_name="甲", act_idx=2, kind="public", content="幕二公开的事"),
                Memory(book_id=book.id, character_name="甲", act_idx=1, kind="private", content="我有秘密", trust_threshold=60),
                Memory(book_id=book.id, character_name="甲", act_idx=1, kind="private", content="证据触发的秘密", clue_code="C01", trust_threshold=90),
            ]
        )
        await session.commit()
        return book.id


async def test_act_isolation_blocks_future_memories(db_session):
    book_id = await _seed_memories(db_session)
    async with db_session() as session:
        visible, locked = await MemoryRetriever(session).visible(
            book_id=book_id, character_name="甲", act_idx=1, trust=0, evidence_codes=set()
        )
    assert "幕一公开的事" in visible
    assert "幕二公开的事" not in visible
    assert locked == 2


async def test_trust_gate_unlocks_private_memory(db_session):
    book_id = await _seed_memories(db_session)
    async with db_session() as session:
        visible, _ = await MemoryRetriever(session).visible(
            book_id=book_id, character_name="甲", act_idx=1, trust=80, evidence_codes=set()
        )
    assert "我有秘密" in visible
    assert "证据触发的秘密" not in visible


async def test_evidence_gate_unlocks_regardless_of_trust(db_session):
    book_id = await _seed_memories(db_session)
    async with db_session() as session:
        visible, _ = await MemoryRetriever(session).visible(
            book_id=book_id, character_name="甲", act_idx=1, trust=0, evidence_codes={"C01"}
        )
    assert "证据触发的秘密" in visible


async def test_query_reranks_visible_memories(db_session):
    book_id = await _seed_memories(db_session)
    async with db_session() as session:
        visible, _ = await MemoryRetriever(session).visible(
            book_id=book_id, character_name="甲", act_idx=1, trust=0,
            evidence_codes=set(), query="幕一公开", limit=1,
        )
    assert visible == ["幕一公开的事"]
