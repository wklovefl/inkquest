import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=90, trust_env=False)
book = next(b for b in c.get("/api/books").json() if b["title"] == "灰烬庄园的午夜钟声")
state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
sid = state["session_id"]
c.post(
    f"/api/sessions/{sid}/chat",
    json={"character": state["characters"][0]["name"], "text": "你昨晚在哪里？"},
)
resp = c.get(f"/api/sessions/{sid}/export")
print(resp.status_code, resp.headers.get("content-type"))
print(resp.text[:500])
