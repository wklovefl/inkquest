import json
from io import BytesIO
from urllib.parse import quote

from PIL import Image


async def _book(client, title: str) -> dict:
    books = (await client.get("/api/books")).json()
    return next(b for b in books if b["title"] == title)


def _png_bytes(color=(200, 180, 150), size=(512, 768)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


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


async def test_portrait_is_deterministic_and_supports_crops(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.art.providers.art_dir", lambda: tmp_path)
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


async def test_scene_differs_by_act(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.art.providers.art_dir", lambda: tmp_path)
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


async def test_player_portrait_is_available(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.art.providers.art_dir", lambda: tmp_path)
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


async def test_all_seed_books_have_art_packs(client):
    checks = {
        1: (["严伯", "阿棠", "顾行舟", "你"], 3),
        2: (["老周", "林素", "陈默", "老许", "你"], 5),
        3: (["阿梨", "周姨", "顾明远", "小赵", "你"], 3),
    }
    for book_id, (names, scenes) in checks.items():
        for name in names:
            if name == "你":
                url = f"/api/art/player/{book_id}.svg"
            elif name in ("老许", "小赵"):
                url = f"/api/art/side/{book_id}/{quote(name)}.svg"
            else:
                url = f"/api/art/portrait/{book_id}/{quote(name)}.svg"
            resp = await client.get(url)
            assert resp.status_code == 200, url
            assert resp.headers["content-type"] == "image/webp", url
        for idx in range(1, scenes + 1):
            resp = await client.get(f"/api/art/scene/{book_id}/{idx}.svg")
            assert resp.status_code == 200
            assert resp.headers["content-type"] == "image/webp"


async def test_art_status_lists_required_and_missing(client):
    book = await _book(client, "雨夜事务所")
    data = (await client.get(f"/api/books/{book['id']}/art")).json()
    assert "阿梨" in data["required"] and "scene_3" in data["required"]
    assert data["missing"] == []
    assert data["wanxiang_url"].startswith("https://tongyi.aliyun.com/wanxiang")


async def test_upload_art_matches_names_and_refreshes_manifest(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.art.providers.art_dir", lambda: tmp_path)
    book = await _book(client, "雨夜事务所")
    resp = await client.post(
        f"/api/books/{book['id']}/art/upload",
        files=[
            ("files", ("阿梨_立绘.png", _png_bytes(), "image/png")),
            ("files", ("scene_1.png", _png_bytes((50, 60, 70), (640, 360)), "image/png")),
            ("files", ("unrelated.png", _png_bytes(), "image/png")),
        ],
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert {item["name"] for item in data["saved"]} == {"阿梨", "scene_1"}
    assert [item["filename"] for item in data["rejected"]] == ["unrelated.png"]
    assert "阿梨" not in data["missing"] and "scene_1" not in data["missing"]
    assert "周姨" in data["missing"]
    portrait = await client.get(f"/api/art/portrait/{book['id']}/{quote('阿梨')}.svg")
    assert portrait.headers["content-type"] == "image/webp"
    scene = await client.get(f"/api/art/scene/{book['id']}/1.svg")
    assert scene.headers["content-type"] == "image/webp"
    manifest_path = tmp_path / str(book["id"]) / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert {asset["name"] for asset in manifest["assets"]} == {"阿梨", "scene_1"}


async def test_ollama_looks_drive_svg_art(client, tmp_path, monkeypatch):
    monkeypatch.setattr("app.art.providers.art_dir", lambda: tmp_path)
    book = await _book(client, "雾港三封信")
    resp = await client.post(f"/api/books/{book['id']}/art/ollama", json={})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["provider"] == "mock"
    assert {"老周", "林素", "陈默", "老许", "你"} <= set(data["generated"])
    assert (tmp_path / str(book["id"]) / "looks.json").exists()
    info = (await client.get(f"/api/books/{book['id']}/art")).json()
    assert info["looks"]["老周"] == data["generated"]["老周"]
    svg = await client.get(f"/api/art/portrait/{book['id']}/{quote('老周')}.svg")
    assert svg.status_code == 200
    assert "svg" in svg.headers["content-type"]
    assert "老周" in svg.text
