import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / "backend" / "data" / "stories" / "ashcroft_manor.txt").read_text(encoding="utf-8")

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=60, trust_env=False)

info = c.post("/api/books/import", json={"title": "灰烬庄园（现场导入）", "text": text}).json()
print("import:", info)
job_id = info.get("job_id")
if job_id:
    for _ in range(60):
        job = c.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "failed"):
            print("job:", job["status"], job["progress"], job["step"], "|", job["message"])
            break
        time.sleep(0.5)
    else:
        print("job timeout")

books = c.get("/api/books").json()
print("books:", [(b["id"], b["title"], b["acts"], b["characters"], b["clues"]) for b in books])

new_book = next(b for b in books if not b["is_seed"])
state = c.post("/api/sessions", json={"book_id": new_book["id"]}).json()
print("session:", state["session_id"], state["act_title"], [x["name"] for x in state["characters"]])
reply = c.post(
    f"/api/sessions/{state['session_id']}/chat",
    json={"character": state["characters"][0]["name"], "text": "你昨晚在哪里？"},
).json()
print("chat:", reply["reply"][:60])
