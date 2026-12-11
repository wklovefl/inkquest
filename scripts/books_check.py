import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False)
books = {b["title"]: b for b in c.get("/api/books").json()}
CASES = [("雾港三封信", "林素"), ("雨夜事务所", "顾明远"), ("灰烬庄园的午夜钟声", "严伯")]

for title, culprit in CASES:
    book = books[title]
    state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
    sid = state["session_id"]
    names = [x["name"] for x in state["characters"]]
    print(f"\n== {title} ({book['profile']}, {book['acts']} acts) ==")
    print("act:", state["act_title"], "| chars:", names)
    for name in names:
        r = c.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？"}).json()
        print("chat", name, "->", r["reply"][:32])
    while True:
        found = c.post(f"/api/sessions/{sid}/search").json()
        if not found.get("clue"):
            break
    st = c.get(f"/api/sessions/{sid}").json()
    print("ready:", st["act_ready"], "| talks", st["act_talks"], "/", st["act_talk_total"],
          "| clues", st["act_clues"], "/", st["act_clue_total"])
    adv = c.post(f"/api/sessions/{sid}/advance").json()
    print("advance:", adv.get("act_idx"), adv.get("act_title"))
    guess = c.post(f"/api/sessions/{sid}/guess", json={"name": culprit}).json()
    print("guess locked:", guess.get("locked"), "|", guess["message"][:40])