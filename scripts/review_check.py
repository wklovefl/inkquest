import httpx

c = httpx.Client(base_url="http://127.0.0.1:8000", timeout=30, trust_env=False)

books = c.get("/api/books").json()
print("books:", [(b["title"], b["profile"], b["acts"]) for b in books])

book = next(b for b in books if b["profile"] == "multi_thread")
data = c.get(f"/api/books/{book['id']}/acts").json()
print("acts:", [(a["idx"], a["title"]) for a in data["acts"]])
print("beats before:", [(b["id"], b["act_idx"]) for b in data["beats"][:5]])

target = next(b for b in data["beats"] if b["act_idx"] == 1)
acts = [{"idx": a["idx"], "title": a["title"], "goal": a["goal"]} for a in data["acts"]]
acts[0]["title"] = acts[0]["title"] + "（校对）"
resp = c.put(
    f"/api/books/{book['id']}/acts",
    json={"acts": acts, "assignments": {str(target["id"]): 2}},
)
print("put:", resp.status_code, resp.json())

after = c.get(f"/api/books/{book['id']}/acts").json()
print("act title:", after["acts"][0]["title"])
print("moved beat:", next(b["act_idx"] for b in after["beats"] if b["id"] == target["id"]))

state = c.post("/api/sessions", json={"book_id": book["id"]}).json()
print("session ok:", state["act_title"], [x["name"] for x in state["characters"]])
