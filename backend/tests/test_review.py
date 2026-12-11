async def _books(client):
    return (await client.get("/api/books")).json()


async def test_seed_library_covers_three_narrative_styles(client):
    books = await _books(client)
    profiles = {b["profile"] for b in books}
    assert {"closed_circle", "multi_thread", "episodic"} <= profiles
    titles = {b["title"] for b in books}
    assert {"灰烬庄园的午夜钟声", "雾港三封信", "雨夜事务所"} <= titles


async def test_act_review_can_move_a_beat(client):
    book = next(b for b in await _books(client) if b["profile"] == "multi_thread")
    data = (await client.get(f"/api/books/{book['id']}/acts")).json()
    target = next(b for b in data["beats"] if b["act_idx"] == 2)
    acts = [{"idx": a["idx"], "title": a["title"], "goal": a["goal"]} for a in data["acts"]]

    resp = await client.put(
        f"/api/books/{book['id']}/acts",
        json={"acts": acts, "assignments": {target["id"]: 1}},
    )
    assert resp.status_code == 200

    after = (await client.get(f"/api/books/{book['id']}/acts")).json()
    moved = next(b for b in after["beats"] if b["id"] == target["id"])
    assert moved["act_idx"] == 1


async def test_act_review_rejects_empty_act(client):
    book = next(b for b in await _books(client) if b["profile"] == "multi_thread")
    data = (await client.get(f"/api/books/{book['id']}/acts")).json()
    acts = [{"idx": a["idx"], "title": a["title"], "goal": a["goal"]} for a in data["acts"]]
    empty_target = 2
    assignments = {b["id"]: 1 for b in data["beats"] if b["act_idx"] == empty_target}

    resp = await client.put(
        f"/api/books/{book['id']}/acts", json={"acts": acts, "assignments": assignments}
    )
    assert resp.status_code == 400
    assert "没有任何事件" in resp.json()["error"]["message"]


async def test_act_review_rejects_unknown_act(client):
    book = next(b for b in await _books(client) if b["profile"] == "episodic")
    data = (await client.get(f"/api/books/{book['id']}/acts")).json()
    acts = [{"idx": a["idx"], "title": a["title"], "goal": a["goal"]} for a in data["acts"]]
    beat = data["beats"][0]

    resp = await client.put(
        f"/api/books/{book['id']}/acts", json={"acts": acts, "assignments": {beat["id"]: 99}}
    )
    assert resp.status_code == 400
    assert "不存在" in resp.json()["error"]["message"]


async def test_renaming_acts_is_persisted(client):
    book = next(b for b in await _books(client) if b["title"] == "雨夜事务所")
    data = (await client.get(f"/api/books/{book['id']}/acts")).json()
    acts = [{"idx": a["idx"], "title": a["title"], "goal": a["goal"]} for a in data["acts"]]
    acts[0]["title"] = "第一案 · 银怀表（人工改名）"

    resp = await client.put(f"/api/books/{book['id']}/acts", json={"acts": acts, "assignments": {}})
    assert resp.status_code == 200

    after = (await client.get(f"/api/books/{book['id']}/acts")).json()
    assert after["acts"][0]["title"] == "第一案 · 银怀表（人工改名）"
