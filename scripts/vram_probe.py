import time

import httpx

r = httpx.post(
    "http://127.0.0.1:11434/api/generate",
    json={"model": "qwen3:4b", "prompt": "只回复：好", "stream": False,
          "keep_alive": "10m", "think": False},
    trust_env=False,
    timeout=180,
)
print("status:", r.status_code, str(r.json())[:120])
time.sleep(1)
