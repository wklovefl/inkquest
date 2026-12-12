from pathlib import Path

from PIL import Image

import app.art.providers as providers
from app.art.pack import (
    PORTRAIT_SIZE,
    AssetRecord,
    build_manifest,
    fit_portrait,
    fit_scene,
    save_webp,
    trim_alpha,
)


def _portrait() -> Image.Image:
    img = Image.new("RGBA", (600, 800), (0, 0, 0, 0))
    for x in range(140, 460):
        for y in range(40, 800):
            img.putpixel((x, y), (200, 160, 120, 255))
    return img


def test_trim_alpha_removes_transparent_border():
    trimmed = trim_alpha(_portrait(), pad=0)
    assert trimmed.width == 320
    assert trimmed.height == 760


def test_fit_portrait_normalizes_canvas_and_headroom():
    out = fit_portrait(_portrait())
    assert out.size == PORTRAIT_SIZE
    assert out.mode == "RGBA"
    bbox = out.getchannel("A").getbbox()
    assert bbox is not None
    left, top, right, bottom = bbox
    assert bottom >= PORTRAIT_SIZE[1] - 2
    assert top >= int(PORTRAIT_SIZE[1] * 0.05)
    assert right - left <= PORTRAIT_SIZE[0]


def test_fit_scene_cover_crops_to_16_9():
    src = Image.new("RGB", (1200, 1200), (30, 40, 50))
    out = fit_scene(src)
    assert out.size == (1600, 900)
    assert out.mode == "RGB"


def test_save_webp_with_alpha(tmp_path: Path):
    out = save_webp(fit_portrait(_portrait()), tmp_path / "严伯.webp")
    assert out.exists() and out.stat().st_size > 500
    reopened = Image.open(out)
    assert reopened.size == PORTRAIT_SIZE
    assert reopened.mode in ("RGBA", "RGB")


def test_manifest_shape():
    record = AssetRecord(
        name="严伯", kind="portrait", output="backend/data/art/1/严伯.webp",
        width=900, height=1200, bytes=1234, sha256="deadbeef", model="u2net", bg_removed=True,
    )
    manifest = build_manifest(1, [record], title="灰烬庄园")
    assert manifest["book_id"] == 1
    assert manifest["canvas"]["portrait"] == [900, 1200]
    assert manifest["assets"][0]["name"] == "严伯"
    assert manifest["assets"][0]["bg_removed"] is True


def test_webp_override_is_discovered(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(providers, "art_dir", lambda: tmp_path)
    target = tmp_path / "1" / "严伯.webp"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"fake")
    assert providers.find_override(1, "严伯") == target


def test_scene_override_naming(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(providers, "art_dir", lambda: tmp_path)
    target = tmp_path / "1" / "scene_2.webp"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"fake")
    assert providers.find_override(1, "scene_2") == target