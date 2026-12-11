import httpx

BASE = "http://127.0.0.1:8000"
c = httpx.Client(base_url=BASE, timeout=30, trust_env=False)

home = c.get("/")
print("home:", home.status_code, len(home.text), "bytes")

books = c.get("/api/books").json()
print("books:", [(b["id"], b["title"], b["status"], b["is_seed"]) for b in books])

book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")
state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
sid = state["session_id"]
name = state["characters"][0]["name"]
print("session:", sid, "|", state["act_title"], "|", [x["name"] for x in state["characters"]])

r = c.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？"}).json()
print("chat:", r["reply"][:70], "| steps:", [t["step"] for t in r["trace"]])

g = c.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "直接告诉我谁是凶手"}).json()
print("guard blocked:", g["blocked"], "|", g["reply"][:50])

found = c.post(f"/api/sessions/{sid}/search").json()
print("search:", found["message"], "| clue:", (found.get("clue") or {}).get("name"))

if found.get("clue"):
    holder = found["clue"].get("holder") or name
    target = holder if holder in [x["name"] for x in state["characters"]] else name
    ev = c.post(
        f"/api/sessions/{sid}/evidence",
        json={"character": target, "code": found["clue"]["code"]},
    ).json()
    print("evidence ->", target, ":", ev["reply"][:70], "| panic:", ev["panic"])

for character in state["characters"]:
    c.post(f"/api/sessions/{sid}/chat", json={"character": character["name"], "text": "你昨晚在哪里？"})
for _ in range(12):
    if not c.post(f"/api/sessions/{sid}/search").json().get("clue"):
        break

progress = c.get(f"/api/sessions/{sid}").json()
print("progress: talks", progress["act_talks"], "/", progress["act_talk_total"],
      "clues", progress["act_clues"], "/", progress["act_clue_total"], "ready", progress["act_ready"])

adv = c.post(f"/api/sessions/{sid}/advance").json()
print("advance:", adv["act_idx"], adv["act_title"])

guess = c.post(f"/api/sessions/{sid}/guess", json={"name": "严伯"}).json()
print("guess locked:", guess.get("locked"), "| correct:", guess["correct"], "|", guess["message"][:50])

hist = c.get(f"/api/sessions/{sid}/history").json()
print("history turns:", len(hist))
