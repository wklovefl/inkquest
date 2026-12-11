"""删除所有非预置书（用于重置演示环境）。"""

import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=30, trust_env=False)
for book in c.get("/api/books").json():
    if not book["is_seed"]:
        c.delete(f"/api/books/{book['id']}")
print([b["title"] for b in c.get("/api/books").json()])
