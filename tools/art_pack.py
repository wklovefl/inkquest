"""Batch-normalize generated art into game-ready assets.

Examples:
  python tools/art_pack.py --book 1 --kind portrait --raw art_src/ashcroft
  python tools/art_pack.py --book 1 --kind scene --raw art_src/ashcroft/scenes
  python tools/art_pack.py --book 1 --kind portrait --raw art_src/ashcroft --keep-bg

Background removal needs the optional dependency:
  pip install "rembg[cpu]"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image  # noqa: E402

from app.art.pack import (  # noqa: E402
    AssetRecord,
    build_manifest,
    fit_portrait,
    fit_scene,
    save_webp,
    sha256_file,
    write_manifest,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def remove_background(img: Image.Image, model: str, alpha_matting: bool) -> Image.Image:
    try:
        from rembg import new_session, remove  # type: ignore
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit(
            "rembg 未安装。请先执行：pip install \"rembg[cpu]\"\n"
            "或者加 --keep-bg，直接使用已经透明/纯色的图。"
        ) from exc
    session = new_session(model)
    return remove(img, session=session, alpha_matting=alpha_matting)


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize portraits/scenes into webp assets")
    parser.add_argument("--book", type=int, default=0, help="book id (used for default output dir)")
    parser.add_argument("--raw", required=True, help="source directory with generated images")
    parser.add_argument("--out", default="", help="output directory (default: backend/data/art/{book})")
    parser.add_argument("--kind", choices=["portrait", "scene"], default="portrait")
    parser.add_argument("--keep-bg", action="store_true", help="skip rembg (portrait only)")
    parser.add_argument("--model", default="u2net", help="rembg model, e.g. u2net / isnet-general-use / birefnet-general")
    parser.add_argument("--alpha-matting", action="store_true", help="better hair edges (slower)")
    parser.add_argument("--quality", type=int, default=88)
    parser.add_argument("--title", default="")
    parser.add_argument("--trim-right", type=float, default=0.0, help="scene: crop fraction from right (watermark)")
    parser.add_argument("--trim-bottom", type=float, default=0.0, help="scene: crop fraction from bottom (watermark)")
    args = parser.parse_args()

    raw_dir = Path(args.raw)
    if not raw_dir.exists():
        raise SystemExit(f"raw dir not found: {raw_dir}")
    out_dir = Path(args.out) if args.out else ROOT / "backend" / "data" / "art" / str(args.book)
    out_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(p for p in raw_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not sources:
        raise SystemExit(f"no images in {raw_dir}")

    records: list[AssetRecord] = []
    for src in sources:
        img = Image.open(src)
        if args.kind == "scene" and (args.trim_right or args.trim_bottom):
            w, h = img.size
            img = img.crop((0, 0, int(w * (1 - args.trim_right)), int(h * (1 - args.trim_bottom))))
        removed = False
        if args.kind == "portrait" and not args.keep_bg:
            img = remove_background(img, args.model, args.alpha_matting)
            removed = True
        normalized = fit_portrait(img) if args.kind == "portrait" else fit_scene(img)
        target = out_dir / f"{src.stem}.webp"
        save_webp(normalized, target, quality=args.quality)
        records.append(
            AssetRecord(
                name=src.stem,
                kind=args.kind,
                output=_rel(target),
                width=normalized.width,
                height=normalized.height,
                bytes=target.stat().st_size,
                sha256=sha256_file(target),
                source=_rel(src),
                model=args.model if removed else "keep-bg",
                bg_removed=removed,
            )
        )
        print(f"{src.name:32s} -> {target.name:24s} {normalized.width}x{normalized.height} {target.stat().st_size // 1024}KB")

    manifest = build_manifest(args.book, records, title=args.title)
    manifest_path = write_manifest(manifest, out_dir / "manifest.json")
    print(f"\nmanifest: {manifest_path}")
    print(f"done: {len(records)} asset(s) -> {out_dir}")


if __name__ == "__main__":
    main()
