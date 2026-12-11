"""Tiny fake Ollama server for adapter tests (stdlib only).

    python scripts/fake_ollama.py            # listens on 127.0.0.1:11434
    $env:LLM_PROFILE="dev"; $env:OLLAMA_BASE_URL="http://127.0.0.1:11434"
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path.endswith("/api/chat"):
            payload = {
                "model": body.get("model", "fake"),
                "message": {"role": "assistant", "content": "（假 Ollama）我听见了，但此刻不便多说。"},
                "done": True,
            }
        else:
            payload = {"model": body.get("model", "fake"), "done": True}
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args: object) -> None:  # silence
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 11434), Handler)
    print("fake ollama on http://127.0.0.1:11434")
    server.serve_forever()
