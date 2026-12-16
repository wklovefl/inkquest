"""Art providers: uploaded/AI image override first, procedural SVG fallback."""
from __future__ import annotations

from pathlib import Path

from app.core.config import settings

# Packed/generated overrides are WebP; prefer them over stale png/jpg uploads.
IMAGE_EXTS = (".webp", ".png", ".jpg", ".jpeg")


def art_dir() -> Path:
    return settings.backend_dir / "data" / "art"


def find_override(book_id: int, key: str) -> Path | None:
    folder = art_dir() / str(book_id)
    if not folder.exists():
        return None
    for ext in IMAGE_EXTS:
        candidate = folder / f"{key}{ext}"
        if candidate.exists():
            return candidate
    return None


def media_type(path: Path) -> str:
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")