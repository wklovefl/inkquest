"""Ollama-generated appearance descriptions used by the procedural SVG portraits.

Ollama is a text model: it cannot emit raster images. When a user opts out of
external art (通义万相), we ask Ollama for a short appearance description per
character and feed it into the deterministic SVG renderer (``portrait.py``).
The descriptions live next to the book's art so they can be inspected/edited.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.art import providers


def looks_path(book_id: int) -> Path:
    return providers.art_dir() / str(book_id) / "looks.json"


def load_looks(book_id: int) -> dict[str, str]:
    path = looks_path(book_id)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    raw = data.get("looks") if isinstance(data, dict) else {}
    return {str(k): str(v) for k, v in (raw or {}).items() if str(v).strip()}


def save_looks(book_id: int, looks: dict[str, str]) -> Path:
    path = looks_path(book_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"book_id": book_id, "looks": looks}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
