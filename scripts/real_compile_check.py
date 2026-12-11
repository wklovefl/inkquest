import time

import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=300, trust_env=False)

for existing in c.get("/api/books").json():
    if existing["title"] == "真实模型编译测试":
        c.delete(f"/api/books/{existing['id']}")
        print("removed previous test book", existing["id"])

text = open("backend/data/stories/ashcroft_manor.txt", encoding="utf-8").read().replace(
    "雪从傍晚开始下", "雪从傍晚开始下（真实模型编译）"
)

info = c.post("/api/books/import", json={"title": "真实模型编译测试", "text": text}).json()
print("import:", info)
jid = info["job_id"]
started = time.perf_counter()
job = {}
while time.perf_counter() - started < 240:
    job = c.get(f"/api/jobs/{jid}").json()
    if job.get("status") in ("done", "failed"):
        break
    time.sleep(2)
print("job:", job.get("status"), f"{time.perf_counter() - started:.1f}s", job.get("message"))
print("log tail:", (job.get("log") or [])[-3:])

book_id = info["book_id"]
data = c.get(f"/api/books/{book_id}/acts").json()
print("acts:", [(a["idx"], a["title"]) for a in data["acts"]])
print("beats:", len(data["beats"]))
detail = c.get(f"/api/books/{book_id}").json()
print("chars:", [(x["name"], x["role"][:12]) for x in detail["characters_detail"]])
print("clues:", [(x["code"], x["name"]) for x in detail["clues_preview"]])

state = c.post("/api/sessions", json={"book_id": book_id}).json()
sid = state["session_id"]
name = state["characters"][0]["name"]
started = time.perf_counter()
reply = c.post(
    f"/api/sessions/{sid}/chat", json={"character": name, "text": "你昨晚在哪里？请说两句。"}
).json()
print(f"real chat: {time.perf_counter() - started:.2f}s -> {reply['reply'][:70]}")
print("trace:", [t["step"] for t in reply["trace"]])
