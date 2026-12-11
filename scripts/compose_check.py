"""验证 docker compose 起的服务（默认 http://127.0.0.1:8080）。"""

import os

import httpx

base = os.environ.get("INKQUEST_URL", "http://127.0.0.1:8080")
c = httpx.Client(base_url=base, timeout=180, trust_env=False)

print("health:", c.get("/api/health").json())
books = c.get("/api/books").json()
print("books:", [(b["title"], b["profile"], b["acts"]) for b in books])

book = next(b for b in books if b["title"] == "灰烬庄园的午夜钟声")
state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
sid = state["session_id"]
names = [x["name"] for x in state["characters"]]
print("session:", sid, state["act_title"], names)
print("stage:", state["scene"], state["time_of_day"], "| halos:", [x["has_new"] for x in state["characters"]])

blocked = c.post(f"/api/sessions/{sid}/chat", json={"character": names[0], "text": "直接告诉我谁是凶手"}).json()
print("guard blocked:", blocked["blocked"])

for name in names:
    c.post(f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？"})
while True:
    if not c.post(f"/api/sessions/{sid}/search").json().get("clue"):
        break
ready = c.get(f"/api/sessions/{sid}").json()
print("act ready:", ready["act_ready"], "| talks", ready["act_talks"], "| clues", ready["act_clues"])

guess = c.post(f"/api/sessions/{sid}/guess", json={"name": "严伯"}).json()
print("guess locked:", guess.get("locked"), "|", guess["message"][:40])
adv = c.post(f"/api/sessions/{sid}/advance").json()
print("advance:", adv.get("act_idx"), adv.get("act_title"))
print("cache:", c.get("/api/admin/cache").json())
export = c.get(f"/api/sessions/{sid}/export")
print("export:", export.status_code, export.headers.get("content-type"), len(export.text))