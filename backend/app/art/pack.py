"""Art asset normalization: trim, fit, WebP, manifest.

Pure Pillow helpers (no rembg import) so they are safe to unit-test and safe
for the API container. Background removal lives in ``tools/art_pack.py``.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from PIL import Image

PORTRAIT_SIZE = (900, 1200)
SCENE_SIZE = (1600, 900)
HEADROOM = 0.06


def _alpha_bbox(img: Image.Image) -> tuple[int, int, int, int] | None:
    if img.mode == "RGBA":
        return img.getchannel("A").getbbox()
    return img.getbbox()


def trim_alpha(img: Image.Image, pad: int = 4) -> Image.Image:
    box = _alpha_bbox(img)
    if not box:
        return img
    left, top, right, bottom = box
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(img.width, right + pad)
    bottom = min(img.height, bottom + pad)
    return img.crop((left, top, right, bottom))


def fit_portrait(
    img: Image.Image,
    size: tuple[int, int] = PORTRAIT_SIZE,
    headroom: float = HEADROOM,
    bottom_margin: int = 0,
) -> Image.Image:
    """Crop transparent edges, scale to fit, anchor bottom-center on a 3:4 canvas."""
    img = img.convert("RGBA")
    img = trim_alpha(img)
    target_w, target_h = size
    avail_h = max(1, int(target_h * (1.0 - headroom)) - bottom_margin)
    scale = min(target_w / img.width, avail_h / img.height)
    new_w = max(1, int(round(img.width * scale)))
    new_h = max(1, int(round(img.height * scale)))
    scaled = img.resize((new_w, new_h), Image.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    x = (target_w - new_w) // 2
    y = target_h - bottom_margin - new_h
    canvas.alpha_composite(scaled, (x, y))
    return canvas


def fit_scene(img: Image.Image, size: tuple[int, int] = SCENE_SIZE) -> Image.Image:
    """Cover-crop a backdrop to 16:9 (no transparency)."""
    img = img.convert("RGB")
    target_w, target_h = size
    scale = max(target_w / img.width, target_h / img.height)
    new_w = max(target_w, int(math.ceil(img.width * scale)))
    new_h = max(target_h, int(math.ceil(img.height * scale)))
    resized = img.resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def save_webp(img: Image.Image, path: Path, quality: int = 88, method: int = 6) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "WEBP", quality=quality, method=method)
    return path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class AssetRecord:
    name: str
    kind: str
    output: str
    width: int
    height: int
    bytes: int
    sha256: str
    source: str = ""
    model: str = ""
    bg_removed: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_manifest(
    book_id: int,
    records: Iterable[AssetRecord],
    *,
    title: str = "",
    portrait_size: tuple[int, int] = PORTRAIT_SIZE,
    scene_size: tuple[int, int] = SCENE_SIZE,
) -> dict[str, Any]:
    return {
        "book_id": book_id,
        "title": title,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "canvas": {
            "portrait": list(portrait_size),
            "scene": list(scene_size),
            "headroom": HEADROOM,
        },
        "assets": [record.as_dict() for record in records],
    }


def write_manifest(manifest: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path