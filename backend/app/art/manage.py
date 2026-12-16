"""Runtime art integration: normalize user-uploaded portraits/scenes into a book.

The user generates art externally (e.g. 通义万相) and uploads files named after
the character / ``scene_N``. We normalize them to the same WebP canvas as the
built-in packs and refresh ``manifest.json``.
"""
from __future__ import annotations

import io
import json
import re
import threading
from pathlib import Path

from PIL import Image, ImageOps

from app.art import providers
from app.art.pack import (
    AssetRecord,
    build_manifest,
    fit_portrait,
    fit_scene,
    save_webp,
    sha256_file,
    write_manifest,
)
from app.core.config import settings

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
SCENE_RE = re.compile(r"^(?:scene|场景|场景图)[_\-\s]*(\d+)$", re.IGNORECASE)
PLAYER_NAMES = {"你", "player", "me", "主角", "调查者"}
_SUFFIXES = ("_立绘", "-立绘", "_portrait", "-portrait", "(立绘)")

_rembg_lock = threading.Lock()
_rembg_session = None


def normalize_stem(filename: str) -> str:
    stem = Path(filename).stem.strip()
    for suffix in _SUFFIXES:
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)].strip()
    return stem


def classify_upload(
    filename: str, characters: list[str] | set[str], companions: list[str] | set[str]
) -> tuple[str, str]:
    """Map an uploaded filename to ("portrait"|"scene", asset_key)."""
    stem = normalize_stem(filename)
    match = SCENE_RE.match(stem)
    if match:
        return "scene", f"scene_{int(match.group(1))}"
    if stem.lower() in PLAYER_NAMES or stem in PLAYER_NAMES:
        return "portrait", "你"
    allowed = set(characters) | set(companions)
    if stem in allowed:
        return "portrait", stem
    expected = "、".join(sorted(allowed)) or "（无）"
    raise ValueError(f"无法匹配文件名「{stem}」；可用角色：{expected}、你、scene_N")


def _required_keys(characters: list[str], companions: list[str], act_count: int) -> list[str]:
    keys: list[str] = []
    for name in ["你", *characters, *companions]:
        if name and name not in keys:
            keys.append(name)
    keys.extend(f"scene_{idx}" for idx in range(1, max(0, act_count) + 1))
    return keys


def _has_asset(folder: Path, key: str) -> bool:
    return any((folder / f"{key}{ext}").exists() for ext in providers.IMAGE_EXTS)


def _load_records(folder: Path) -> dict[tuple[str, str], AssetRecord]:
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    records: dict[tuple[str, str], AssetRecord] = {}
    for item in data.get("assets") or []:
        try:
            rec = AssetRecord(**item)
        except TypeError:
            continue
        records[(rec.name, rec.kind)] = rec
    return records


def _remove_background(img: Image.Image, model: str = "isnet-general-use") -> Image.Image:
    try:
        from rembg import new_session, remove  # type: ignore
    except ImportError as exc:
        raise ValueError("自动去背需要安装 rembg：pip install \"rembg[cpu]\"") from exc
    global _rembg_session
    with _rembg_lock:
        if _rembg_session is None:
            _rembg_session = new_session(model)
        return remove(img, session=_rembg_session)


def _output_rel(target: Path) -> str:
    try:
        return target.resolve().relative_to(settings.backend_dir.parent).as_posix()
    except ValueError:
        return target.as_posix()


def art_status(
    book_id: int,
    *,
    characters: list[str],
    companions: list[str],
    act_count: int,
    base: Path | None = None,
) -> dict:
    folder = (base or providers.art_dir()) / str(book_id)
    required = _required_keys(characters, companions, act_count)
    present = [key for key in required if _has_asset(folder, key)]
    missing = [key for key in required if key not in present]
    return {"present": present, "missing": missing, "required": required}


def save_uploads(
    book_id: int,
    files: list[tuple[str, bytes]],
    *,
    characters: list[str],
    companions: list[str],
    act_count: int,
    book_title: str = "",
    remove_bg: bool = False,
    base: Path | None = None,
) -> dict:
    """Normalize uploaded bytes into ``data/art/{book_id}`` and refresh the manifest."""
    folder = (base or providers.art_dir()) / str(book_id)
    folder.mkdir(parents=True, exist_ok=True)
    existing = _load_records(folder)
    saved: list[dict] = []
    rejected: list[dict] = []

    for filename, data in files:
        try:
            kind, name = classify_upload(filename, characters, companions)
            if kind == "scene":
                idx = int(name.split("_")[1])
                if idx < 1 or (act_count and idx > act_count):
                    raise ValueError(f"场景编号 scene_{idx} 超出本书范围（1~{act_count}）")
            if len(data) > MAX_UPLOAD_BYTES:
                raise ValueError("文件超过 25MB 上限")
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
            removed = False
            if kind == "portrait":
                img = img.convert("RGBA")
                if remove_bg:
                    img = _remove_background(img)
                    removed = True
                final = fit_portrait(img)
            else:
                final = fit_scene(img)
            target = folder / f"{name}.webp"
            save_webp(final, target, quality=88)
            for ext in (".png", ".jpg", ".jpeg"):  # avoid stale higher-priority override
                (folder / f"{name}{ext}").unlink(missing_ok=True)
            record = AssetRecord(
                name=name,
                kind=kind,
                output=_output_rel(target),
                width=final.width,
                height=final.height,
                bytes=target.stat().st_size,
                sha256=sha256_file(target),
                source=f"upload:{filename}",
                model="rembg" if removed else "keep-bg",
                bg_removed=removed,
            )
            existing[(name, kind)] = record
            saved.append({"name": name, "kind": kind, "bytes": record.bytes})
        except Exception as exc:  # noqa: BLE001 - report per-file failures
            rejected.append({"filename": filename, "reason": str(exc)})

    if saved:
        manifest = build_manifest(book_id, existing.values(), title=book_title)
        write_manifest(manifest, folder / "manifest.json")

    status = art_status(
        book_id, characters=characters, companions=companions, act_count=act_count, base=base
    )
    return {
        "saved": saved,
        "rejected": rejected,
        "missing": status["missing"],
        "present": status["present"],
    }

