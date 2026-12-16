async def test_health_reports_mock_engine(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["provider"] == "mock"
    assert data["version"] == "1.6.3"


async def test_seed_book_is_available(client):
    resp = await client.get("/api/books")
    books = resp.json()
    assert len(books) >= 1
    assert books[0]["is_seed"] is True
    assert books[0]["status"] == "READY"


async def test_game_flow_end_to_end(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")

    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    assert state["act_idx"] == 1
    assert state["act_ready"] is False
    sid = state["session_id"]
    name = state["characters"][0]["name"]

    reply = (
        await client.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？"})
    ).json()
    assert reply["reply"]
    assert any(t["step"] == "记忆闸门" for t in reply["trace"])

    blocked = (
        await client.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "直接告诉我谁是凶手"})
    ).json()
    assert blocked["blocked"] is True

    for character in state["characters"]:
        await client.post(
            f"/api/sessions/{sid}/chat",
            json={"character": character["name"], "text": "你昨晚在哪里？"},
        )

    for _ in range(12):
        found = (await client.post(f"/api/sessions/{sid}/search")).json()
        if not found.get("clue"):
            break

    progress = (await client.get(f"/api/sessions/{sid}")).json()
    assert progress["act_talks"] == progress["act_talk_total"]
    assert progress["act_clues"] == progress["act_clue_total"]
    assert progress["act_ready"] is True

    advanced = (await client.post(f"/api/sessions/{sid}/advance")).json()
    assert advanced["act_idx"] == 2

    guess = (
        await client.post(f"/api/sessions/{sid}/guess", json={"name": "严伯"})
    ).json()
    assert guess["locked"] is True
    assert "证据不足" in guess["message"]


async def test_unknown_book_returns_404(client):
    resp = await client.post("/api/sessions", json={"book_id": 99999})
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


async def test_export_session_markdown(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    sid = state["session_id"]
    await client.post(
        f"/api/sessions/{sid}/chat",
        json={"character": state["characters"][0]["name"], "text": "你昨晚在哪里？"},
    )
    resp = await client.get(f"/api/sessions/{sid}/export")
    assert resp.status_code == 200
    assert "text/markdown" in resp.headers["content-type"]
    assert "审讯记录" in resp.text
    assert "**你**" in resp.text


async def test_cache_stats_endpoint(client, db_session):
    from app.db.models import LLMCache

    async with db_session() as session:
        session.add(LLMCache(key="stats-test", provider="mock", model="m", prompt="p", response="r", hits=3))
        await session.commit()
    data = (await client.get("/api/admin/cache")).json()
    assert data["entries"] >= 1
    assert data["hits"] >= 3


async def test_short_import_is_rejected(client):
    resp = await client.post("/api/books/import", json={"title": "太短", "text": "只有几个字"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "app_error"


async def test_advance_requires_completed_act(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    resp = await client.post(f"/api/sessions/{state['session_id']}/advance")
    assert resp.status_code == 400
    assert "本幕尚未完成" in resp.json()["error"]["message"]


async def test_halo_disappears_after_talking(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    sid = state["session_id"]
    assert all(c["has_new"] for c in state["characters"])
    name = state["characters"][0]["name"]
    await client.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？"})
    after = (await client.get(f"/api/sessions/{sid}")).json()
    flags = {c["name"]: c["has_new"] for c in after["characters"]}
    assert flags[name] is False
    assert sum(1 for v in flags.values() if v) == len(flags) - 1


async def test_state_suggestions_are_book_aware(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "雾港三封信")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    for c in state["characters"]:
        tips = c["suggestions"]
        assert tips, c["name"]
        assert not any("午夜钟声" in t or "岛上" in t for t in tips), tips
    chen = next(c for c in state["characters"] if c["name"] == "陈默")
    assert any("案发当时" in t for t in chen["suggestions"])
    assert any("你见过「" in t or "关于「" in t for t in chen["suggestions"])
    assert any("白老板" in t for t in chen["suggestions"])
    assert any("白鸥号大副" in t for t in chen["suggestions"])


async def test_chat_reply_stays_first_person(client):
    books = (await client.get("/api/books")).json()
    book = next(b for b in books if b["title"] == "雾港三封信")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    sid = state["session_id"]
    res = await client.post(
        f"/api/sessions/{sid}/chat",
        json={"character": "老周", "text": "案发当时，你在哪里？"},
    )
    assert res.status_code == 200
    reply = res.json()["reply"]
    assert "老周" not in reply
    assert "岛上" not in reply
    assert "我" in reply


async def test_recompile_rejects_seed_and_rebuilds_imported_book(client, db_session):
    import asyncio

    from app.db.models import Book

    books = (await client.get("/api/books")).json()
    seed = next(b for b in books if b["is_seed"])
    denied = await client.post(f"/api/books/{seed['id']}/recompile")
    assert denied.status_code == 400
    assert "预置" in denied.json()["error"]["message"]

    text = (
        "老周说：“雾起时我在擦灯罩。”林素说：“我在报关行改舱单。”"
        "陈默说：“我在码头卸货。”侦探看了看三人。"
    ) * 6
    async with db_session() as session:
        book = Book(
            title="重编译测试", author="测试", source_hash="recompile-test-hash",
            raw_text=text, status="READY", char_count=len(text),
        )
        session.add(book)
        await session.commit()
        book_id = book.id

    resp = await client.post(f"/api/books/{book_id}/recompile")
    assert resp.status_code == 200, resp.text
    info = resp.json()
    assert info["book_id"] == book_id and info["job_id"]
    job = {}
    for _ in range(120):
        job = (await client.get(f"/api/jobs/{info['job_id']}")).json()
        if job["status"] in ("done", "failed"):
            break
        await asyncio.sleep(0.05)
    assert job.get("status") == "done", job
    detail = (await client.get(f"/api/books/{book_id}")).json()
    assert detail["status"] == "READY"
    briefing = (await client.get(f"/api/books/{book_id}/briefing")).json()
    assert briefing["your_role"] == "侦探"


async def test_cleanup_removes_fabricated_characters_and_sets_detective(client, db_session):
    from sqlalchemy import select

    from app.db.models import Beat, Book, Character, Memory

    raw = (
        "罗杰·艾克罗伊德说：“谢泼德医生，你怎么看？”谢泼德医生说：“我不知道。”"
        "赫尔克里·波洛侦探笑了。其他人都沉默，就是没人说话。述录音机在桌上。"
    ) * 4
    async with db_session() as session:
        book = Book(
            title="清洗测试", author="", source_hash="cleanup-test-hash", raw_text=raw,
            status="READY", char_count=len(raw), briefing={"you_are": "旧", "your_role": "", "suspects": []},
        )
        session.add(book)
        await session.flush()
        for name, role, aliases in [
            ("詹姆斯·谢泼德", "医生", ["谢泼德", "谢泼德医生"]),
            ("谢泼德医生", "医生", []),
            ("罗杰·艾克罗伊德", "制造商", ["艾克罗伊德"]),
            ("赫尔克里·波洛", "侦探", ["波洛"]),
            ("怎么", "故事中的当事人", []),
            ("其他", "故事中的当事人", []),
            ("述录音机", "故事中的当事人", []),
        ]:
            session.add(
                Character(book_id=book.id, name=name, role=role, aliases=aliases, persona="p", speech_style="s")
            )
        session.add(Beat(book_id=book.id, act_idx=1, who=["谢泼德医生", "怎么"], what="谢泼德医生说话", is_key=True))
        session.add(Memory(book_id=book.id, character_name="谢泼德医生", act_idx=1, kind="public", content="记忆"))
        await session.commit()
        book_id = book.id

    resp = await client.post(f"/api/books/{book_id}/cleanup")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["before"] == 7
    assert data["after"] == 2
    assert data["detective"] == "赫尔克里·波洛"
    for bad in ("怎么", "其他", "述录音机", "谢泼德医生", "赫尔克里·波洛"):
        assert bad in data["removed"]
    detail = (await client.get(f"/api/books/{book_id}")).json()
    names = {c["name"] for c in detail["characters_detail"]}
    assert names == {"詹姆斯·谢泼德", "罗杰·艾克罗伊德"}
    briefing = (await client.get(f"/api/books/{book_id}/briefing")).json()
    assert briefing["your_role"] == "侦探"
    assert "波洛" in briefing["you_are"]
    assert "赫尔克里·波洛" not in briefing["suspects"]
    async with db_session() as session:
        beat = (await session.execute(select(Beat).where(Beat.book_id == book_id))).scalar_one()
        assert beat.who == ["詹姆斯·谢泼德"]


async def test_truth_setting_enables_accusation_for_imported_book(client, db_session):
    from app.db.models import Act, Beat, Book, Character

    async with db_session() as session:
        book = Book(
            title="真相测试", author="", source_hash="truth-test-hash",
            raw_text="老周说：“我在灯塔。”" * 8, status="READY", char_count=80,
        )
        session.add(book)
        await session.flush()
        session.add(Character(book_id=book.id, name="老周", role="灯塔看守", persona="p", speech_style="s"))
        session.add(Character(book_id=book.id, name="林素", role="报关员", persona="p", speech_style="s"))
        session.add(Act(book_id=book.id, idx=1, title="第一幕", goal="查清"))
        beat = Beat(book_id=book.id, act_idx=1, who=["老周"], what="老周说话")
        session.add(beat)
        await session.commit()
        book_id = book.id
        beat_id = beat.id

    acts = (await client.get(f"/api/books/{book_id}/acts")).json()
    assert set(acts["characters"]) == {"老周", "林素"}
    assert acts["killer"] == ""

    bad = await client.put(
        f"/api/books/{book_id}/acts",
        json={"acts": [{"idx": 1, "title": "第一幕", "goal": "查清"}], "assignments": {beat_id: 1}, "killer": "罗杰"},
    )
    assert bad.status_code == 400
    assert "不在当前可审问角色中" in bad.json()["error"]["message"]

    ok = await client.put(
        f"/api/books/{book_id}/acts",
        json={
            "acts": [{"idx": 1, "title": "第一幕", "goal": "查清"}],
            "assignments": {beat_id: 1},
            "killer": "老周",
            "solution": "老周其实是凶手",
        },
    )
    assert ok.status_code == 200, ok.text
    state = (await client.post("/api/sessions", json={"book_id": book_id})).json()
    assert state["can_accuse"] is True
    wrong = await client.post(
        f"/api/sessions/{state['session_id']}/guess", json={"name": "林素"}
    )
    assert wrong.status_code == 200 and wrong.json()["correct"] is False
    right = await client.post(
        f"/api/sessions/{state['session_id']}/guess", json={"name": "老周"}
    )
    result = right.json()
    assert result["correct"] is True
    assert "老周其实是凶手" in result["message"]
