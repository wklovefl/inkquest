import time

import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False)

state = c.post("/api/sessions", json={"book_id": 1}).json()
reply = c.post(
    f"/api/sessions/{state['session_id']}/chat",
    json={"character": state["characters"][0]["name"], "text": "你昨晚在哪里？"},
).json()
print("reply:", reply["reply"])
print("trace:", [t["step"] for t in reply["trace"]])

text = open("backend/data/stories/ashcroft_manor.txt", encoding="utf-8").read()
text = text.replace("雪从傍晚开始下", "雪从傍晚开始下（模型降级测试版）")
info = c.post("/api/books/import", json={"title": "降级测试", "text": text}).json()
print("import:", info)
jid = info.get("job_id")
job = {}
if jid:
    for _ in range(60):
        job = c.get(f"/api/jobs/{jid}").json()
        if job.get("status") in ("done", "failed"):
            break
        time.sleep(0.5)
    print("fallback job:", job.get("status"), job.get("progress"), job.get("message"))
    print("log tail:", (job.get("log") or [])[-2:])
else:
    print("cached:", info)
