from urllib.parse import quote


async def _book(client, title: str) -> dict:
    books = (await client.get("/api/books")).json()
    return next(b for b in books if b["title"] == title)


async def test_briefing_contains_story_suspects_and_art(client):
    book = await _book(client, "灰烬庄园的午夜钟声")
    data = (await client.get(f"/api/books/{book["id"]}/briefing")).json()
    assert data["you_are"] and data["background"] and data["incident"]
    assert data["objective"] and data["time"] and data["place"] and data["your_role"]
    assert isinstance(data["companions"], list)
    assert len(data["suspects"]) == 3
    assert all(s["portrait_url"].startswith("/api/art/portrait/") for s in data["suspects"])
    assert data["player_portrait_url"].endswith(".svg")
    assert data["scene_url"].endswith("/1.svg")


async def test_portrait_is_deterministic_and_supports_crops(client):
    url = f"/api/art/portrait/3/{quote("阿梨")}.svg"
    first = await client.get(url)
    second = await client.get(url)
    assert first.status_code == 200
    assert "svg" in first.headers["content-type"]
    assert first.text == second.text
    assert "阿梨" in first.text
    head = await client.get(url + "?view=head")
    assert 'viewBox="108 92 204 196"' in head.text
    card = await client.get(url + "?view=card")
    assert 'viewBox="56 64 308 386"' in card.text


async def test_scene_differs_by_act(client):
    one = await client.get("/api/art/scene/3/1.svg")
    two = await client.get("/api/art/scene/3/2.svg")
    assert one.status_code == 200 and two.status_code == 200
    assert one.text != two.text
    assert 'viewBox="0 0 1600 900"' in one.text


async def test_game_state_carries_scene_and_portraits(client):
    book = await _book(client, "灰烬庄园的午夜钟声")
    state = (await client.post("/api/sessions", json={"book_id": book["id"]})).json()
    assert state["scene_url"].endswith(f"/{state["act_idx"]}.svg")
    assert state["scene"] in ("hall", "study", "office", "lighthouse", "warehouse")
    assert state["time_of_day"]
    assert state["characters"][0]["portrait_url"].startswith("/api/art/portrait/")


async def test_player_portrait_is_available(client):
    resp = await client.get("/api/art/player/3.svg")
    assert resp.status_code == 200
    assert "你" in resp.text


async def test_builtin_art_pack_overrides_svg(client):
    portrait = await client.get(f"/api/art/portrait/1/{quote("严伯")}.svg")
    player = await client.get("/api/art/player/1.svg")
    scene = await client.get("/api/art/scene/1/1.svg")
    for resp in (portrait, player, scene):
        assert resp.status_code == 200
        assert resp.headers["content-type"] in ("image/webp", "image/png", "image/jpeg")
        assert len(resp.content) > 1000


async def test_briefing_companions_have_portraits(client):
    book = await _book(client, "雾港三封信")
    data = (await client.get(f"/api/books/{book['id']}/briefing")).json()
    assert data["companions"], "mist_harbor should declare a companion"
    url = data["companions"][0]["portrait_url"]
    assert url.startswith("/api/art/side/")
    resp = await client.get(url)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("image/")


async def test_companion_uses_uploaded_art(client):
    book = await _book(client, "雾港三封信")
    resp = await client.get(f"/api/art/side/{book['id']}/老许.svg")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/webp"
    assert len(resp.content) > 1000
