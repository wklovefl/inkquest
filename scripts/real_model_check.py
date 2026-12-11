"""用真实本地模型走一遍对话，输出延迟与模型信息。"""
import time

import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=300, trust_env=False)

print("health:", c.get("/api/health").json())

book = next(b for b in c.get("/api/books").json() if b["title"] == "灰烬庄园的午夜钟声")
state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
sid = state["session_id"]
name = state["characters"][0]["name"]

started = time.perf_counter()
reply = c.post(
    f"/api/sessions/{sid}/chat",
    json={"character": name, "text": "你昨晚在哪里？请说两句。"},
).json()
elapsed = time.perf_counter() - started
print(f"first chat: {elapsed:.2f}s -> {reply['reply'][:80]}")
print("trace:", [(t["step"], t["detail"][:40]) for t in reply["trace"]])

started = time.perf_counter()
again = c.post(
    f"/api/sessions/{sid}/chat",
    json={"character": name, "text": "再说一遍，你昨晚在哪里？"},
).json()
print(f"second chat: {time.perf_counter() - started:.2f}s -> {again['reply'][:60]}")
