"""Sync preset art from ``backend/data/art/src`` into per-book art folders.

  src/grow_ready    -> book 1 灰烬庄园（严伯/阿棠/顾行舟/你）
  src/grow_scenes   -> book 1 scene_1..3
  src/smoggy_ready  -> book 2 雾港三封信（老周/林素/陈默/老许）
  src/smoggy_scenes -> book 2 scene_1..3 (+ scene_4/5 dawn-graded)
  src/rain_ready    -> book 3 雨夜事务所（阿梨/周姨/顾明远/小赵）
  src/rain_scenes   -> book 3 scene_1..3

Books 2/3 reuse book 1's player portrait (你, same investigator).

Usage:
  python tools/art_sync.py            # all books
  python tools/art_sync.py --book 2
  python tools/art_sync.py --keep-bg  # skip rembg (faster)
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image, ImageEnhance  # noqa: E402

from app.art.pack import (  # noqa: E402
    AssetRecord,
    build_manifest,
    fit_portrait,
    fit_scene,
    save_webp,
    sha256_file,
    write_manifest,
)

SRC = ROOT / "backend" / "data" / "art" / "src"
ART = ROOT / "backend" / "data" / "art"

BOOKS = {
    1: {"key": "grow", "title": "灰烬庄园的午夜钟声"},
    2: {"key": "smoggy", "title": "雾港三封信"},
    3: {"key": "rain", "title": "雨夜事务所"},
}


def _rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def dawn_grade(img: Image.Image) -> Image.Image:
    """Warm, brighter version used to derive dawn scenes for extra acts."""
    img = img.convert("RGB")
    img = ImageEnhance.Brightness(img).enhance(1.22)
    img = ImageEnhance.Contrast(img).enhance(0.92)
    r, g, b = img.split()
    r = r.point(lambda v: min(255, int(v * 1.10)))
    g = g.point(lambda v: min(255, int(v * 1.03)))
    b = b.point(lambda v: max(0, int(v * 0.82)))
    return Image.merge("RGB", (r, g, b))


def sync_book(book_id: int, keep_bg: bool = False, model: str = "isnet-general-use") -> None:
    meta = BOOKS[book_id]
    key = meta["key"]
    out_dir = ART / str(book_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.webp"):  # full replacement; manifest rewritten below
        old.unlink()

    session = None
    if not keep_bg:
        from rembg import new_session  # type: ignore

        session = new_session(model)

    records: list[AssetRecord] = []

    def add_portrait(name: str, src: Path, reuse_from: Path | None = None) -> None:
        target = out_dir / f"{name}.webp"
        if reuse_from is not None and reuse_from.exists():
            shutil.copyfile(reuse_from, target)
            removed, used_model = True, model
        else:
            img = Image.open(src).convert("RGBA")
            removed, used_model = False, "keep-bg"
            if session is not None:
                from rembg import remove  # type: ignore

                img = remove(img, session=session)
                removed, used_model = True, model
            save_webp(fit_portrait(img), target, quality=88)
        records.append(
            AssetRecord(
                name=name,
                kind="portrait",
                output=_rel(target),
                width=900,
                height=1200,
                bytes=target.stat().st_size,
                sha256=sha256_file(target),
                source=_rel(src),
                model=used_model,
                bg_removed=removed,
            )
        )
        print(f"  [portrait] {name:6s} <- {src.name}")

    def add_scene(name: str, src: Path, *, grade: bool = False, source: str = "") -> None:
        img = Image.open(src)
        if grade:
            img = dawn_grade(img)
        target = out_dir / f"{name}.webp"
        save_webp(fit_scene(img), target, quality=88)
        records.append(
            AssetRecord(
                name=name,
                kind="scene",
                output=_rel(target),
                width=1600,
                height=900,
                bytes=target.stat().st_size,
                sha256=sha256_file(target),
                source=source or _rel(src),
                model="dawn-grade" if grade else "keep-bg",
                bg_removed=False,
            )
        )
        print(f"  [scene]    {name:10s} <- {src.name}{' (dawn grade)' if grade else ''}")

    own_ready = sorted((SRC / f"{key}_ready").glob("*.png"))
    scene_files = sorted((SRC / f"{key}_scenes").glob("scene_*.png"))

    # same investigator across worlds: books 2/3 reuse book 1's processed 你.webp
    if book_id in (2, 3):
        add_portrait("你", SRC / "grow_ready" / "你.png", reuse_from=ART / "1" / "你.webp")

    for src in own_ready:
        add_portrait(src.stem, src)

    for idx, src in enumerate(scene_files, start=1):
        add_scene(f"scene_{idx}", src)

    if book_id == 2:  # 5 acts, 3 new scenes -> derive the last two as dawn variants
        by_idx = {idx: p for idx, p in enumerate(scene_files, start=1)}
        add_scene("scene_4", by_idx[2], grade=True, source=f"graded:{_rel(by_idx[2])}")
        add_scene("scene_5", by_idx[1], grade=True, source=f"graded:{_rel(by_idx[1])}")

    manifest = build_manifest(book_id, records, title=meta["title"])
    write_manifest(manifest, out_dir / "manifest.json")
    print(f"book {book_id}: {len(records)} assets -> {_rel(out_dir)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync preset art packs for the three seed books")
    parser.add_argument("--book", type=int, default=0, help="book id (1/2/3), default all")
    parser.add_argument("--keep-bg", action="store_true", help="skip rembg background removal")
    parser.add_argument("--model", default="isnet-general-use", help="rembg model")
    args = parser.parse_args()

    ids = [args.book] if args.book else [1, 2, 3]
    for book_id in ids:
        if book_id not in BOOKS:
            raise SystemExit(f"unknown book: {book_id}")
        print(f"== book {book_id} ({BOOKS[book_id]['title']}) ==")
        sync_book(book_id, keep_bg=args.keep_bg, model=args.model)


if __name__ == "__main__":
    main()
