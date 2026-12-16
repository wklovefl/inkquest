from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compiler.cleanup import cleanup_book_characters
from app.compiler.mobi import MobiError, looks_like_mobi, parse_mobi
from app.compiler.pipeline import BookCompiler, sha256_text
from app.art import looks as art_looks
from app.art import manage as art_manage
from app.art.portrait import render_portrait
from app.art.providers import find_override, media_type as art_media_type
from app.art.scene import render_scene
from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.core.logging import get_logger
from app.db.models import Act as ActRow
from app.db.models import Beat as BeatRow
from app.db.models import Book
from app.db.models import Character as CharRow
from app.db.models import Clue as ClueRow
from app.db.models import CompileJob
from app.db.models import DialogueTurn
from app.db.models import GameSession
from app.db.models import LLMCache
from app.db.models import Memory
from app.db.session import get_db, get_session_factory
from app.game.service import GameService
from app.llm.factory import build_client

log = get_logger(__name__)
router = APIRouter()
WANXIANG_URL = "https://tongyi.aliyun.com/wanxiang/"


# ---------------- schemas ----------------


class ImportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1)
    author: str = ""
    profile: str | None = None


class SessionRequest(BaseModel):
    book_id: int


class ChatRequest(BaseModel):
    character: str
    text: str


class EvidenceRequest(BaseModel):
    character: str
    code: str


class GuessRequest(BaseModel):
    name: str


class ActEdit(BaseModel):
    idx: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=60)
    goal: str = ""


class ActReviewRequest(BaseModel):
    acts: list[ActEdit] = Field(min_length=1)
    assignments: dict[int, int] = Field(default_factory=dict)
    killer: str | None = None
    solution: str | None = None


# ---------------- compile job runner ----------------


async def _run_compile(book_id: int, job_id: int, profile: str | None) -> None:
    factory = get_session_factory()
    async with factory() as session:
        job = await session.get(CompileJob, job_id)
        book = await session.get(Book, book_id)
        if job is None or book is None:
            return
        compiler = BookCompiler(profile)

        async def progress(pct: int, step: str, msg: str) -> None:
            job.progress = pct
            job.step = step
            job.message = msg
            job.log = list(job.log or []) + [{"t": datetime.utcnow().isoformat(timespec="seconds"), "p": pct, "s": step, "m": msg}]
            await session.commit()

        try:
            job.status = "running"
            await session.commit()
            bundle = await compiler.compile_text(session, book, profile=profile, progress=progress)
            job.status = "done"
            job.progress = 100
            job.step = "完成"
            job.message = bundle.summary
            job.finished_at = datetime.utcnow()
        except Exception as exc:  # noqa: BLE001
            log.exception("compile failed")
            book.status = "FAILED"
            job.status = "failed"
            job.message = str(exc)[:500]
            job.finished_at = datetime.utcnow()
        finally:
            await session.commit()
            await compiler.aclose()


async def _create_import(db: AsyncSession, title: str, text: str, author: str, profile: str | None) -> dict:
    text = text.strip()
    if len(text) < 50:
        raise AppError("文本太短了，至少 50 个字符")
    if len(text) > settings.max_import_chars:
        raise AppError(f"文本过长，最多 {settings.max_import_chars} 字符；长篇请按章节分批导入")
    source_hash = sha256_text(text)
    exists = (await db.execute(select(Book).where(Book.source_hash == source_hash))).scalar_one_or_none()
    if exists is not None:
        return {"book_id": exists.id, "job_id": None, "cached": True, "status": exists.status, "title": exists.title}

    book = Book(
        title=title.strip()[:120], author=author.strip()[:120], source_hash=source_hash,
        raw_text=text, status="COMPILING", char_count=len(text),
    )
    db.add(book)
    await db.flush()
    job = CompileJob(book_id=book.id, status="pending", progress=0, step="排队中", log=[])
    db.add(job)
    await db.commit()
    return {"book_id": book.id, "job_id": job.id, "cached": False, "status": book.status, "title": book.title}


# ---------------- health / admin ----------------


@router.get("/api/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict:
    spec = settings.resolve_llm()
    books = (await db.execute(select(func.count(Book.id)))).scalar() or 0
    return {
        "status": "ok",
        "profile": settings.llm_profile,
        "provider": spec.provider,
        "compile_model": spec.compile_model,
        "npc_model": spec.npc_model,
        "keep_alive": spec.keep_alive,
        "cache": settings.cache_enabled,
        "books": books,
        "version": "1.6.3",
    }


@router.get("/api/admin/cache")
async def cache_stats(db: AsyncSession = Depends(get_db)) -> dict:
    entries = (await db.execute(select(func.count(LLMCache.key)))).scalar() or 0
    hits = (await db.execute(select(func.coalesce(func.sum(LLMCache.hits), 0)))).scalar() or 0
    return {"enabled": settings.cache_enabled, "entries": int(entries), "hits": int(hits)}


@router.get("/api/admin/llm")
async def llm_info() -> dict:
    spec = settings.resolve_llm()
    return {
        "profile": settings.llm_profile,
        "provider": spec.provider,
        "compile_model": spec.compile_model,
        "npc_model": spec.npc_model,
        "keep_alive": spec.keep_alive,
        "think": spec.think,
        "base_url": spec.base_url,
    }


@router.post("/api/admin/llm/unload")
async def llm_unload() -> dict:
    from app.llm.ollama import OllamaClient

    spec = settings.resolve_llm()
    if spec.provider != "ollama":
        return {"ok": True, "message": f"{spec.provider} 模式无需释放显存"}
    client = OllamaClient(
        model=spec.compile_model, base_url=spec.base_url, think=spec.think, keep_alive=0
    )
    try:
        await client.unload()
        if spec.npc_model != spec.compile_model:
            await client.unload()
    finally:
        await client.aclose()
    return {"ok": True, "message": "已请求 Ollama 释放显存"}


@router.post("/api/admin/llm/warmup")
async def llm_warmup() -> dict:  # noqa: D401
    from app.llm.factory import build_client

    spec = settings.resolve_llm()
    if spec.provider == "mock":
        return {"ok": True, "message": "mock 模式无需预热"}
    client = build_client(spec, "npc", None)
    try:
        await client.complete("回复：好", temperature=0.1)
    finally:
        await client.aclose()
    return {"ok": True, "message": f"已预热 {spec.npc_model}"}


# ---------------- books ----------------


def _book_brief(book: Book, acts: int, chars: int, clues: int) -> dict:
    return {
        "id": book.id, "title": book.title, "author": book.author, "status": book.status,
        "profile": book.profile, "summary": book.summary, "char_count": book.char_count,
        "is_seed": book.is_seed, "acts": acts, "characters": chars, "clues": clues,
        "created_at": book.created_at.isoformat(timespec="seconds") if book.created_at else None,
    }


@router.get("/api/books")
async def list_books(db: AsyncSession = Depends(get_db)) -> list[dict]:
    books = list(
        (await db.execute(select(Book).order_by(Book.is_seed.desc(), Book.id.desc()))).scalars().all()
    )
    out = []
    for book in books:
        acts = (await db.execute(select(func.count(ActRow.id)).where(ActRow.book_id == book.id))).scalar() or 0
        chars = (await db.execute(select(func.count(CharRow.id)).where(CharRow.book_id == book.id))).scalar() or 0
        clues = (await db.execute(select(func.count(ClueRow.id)).where(ClueRow.book_id == book.id))).scalar() or 0
        out.append(_book_brief(book, acts, chars, clues))
    return out


@router.get("/api/books/{book_id}")
async def get_book(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    acts = list(
        (await db.execute(select(ActRow).where(ActRow.book_id == book_id).order_by(ActRow.idx))).scalars().all()
    )
    chars = list((await db.execute(select(CharRow).where(CharRow.book_id == book_id))).scalars().all())
    clues = list(
        (
            await db.execute(
                select(ClueRow).where(ClueRow.book_id == book_id, ClueRow.act_idx <= 1)
            )
        ).scalars().all()
    )
    return {
        **_book_brief(book, len(acts), len(chars), len(clues)),
        "acts_detail": [{"idx": a.idx, "title": a.title, "goal": a.goal} for a in acts],
        "characters_detail": [
            {"name": c.name, "role": c.role, "persona": c.persona, "speech_style": c.speech_style}
            for c in chars
        ],
        "clues_preview": [{"code": c.code, "name": c.name, "room": c.room} for c in clues],
    }


@router.delete("/api/books/{book_id}")
async def delete_book(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    await db.delete(book)
    await db.commit()
    return {"ok": True}


@router.post("/api/books/import")
async def import_book(
    req: ImportRequest, background: BackgroundTasks, db: AsyncSession = Depends(get_db)
) -> dict:
    info = await _create_import(db, req.title, req.text, req.author, req.profile)
    if info["job_id"]:
        background.add_task(_run_compile, info["book_id"], info["job_id"], req.profile)
    return info


@router.post("/api/books/upload")
async def upload_book(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(""),
    author: str = Form(""),
    profile: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw = await file.read()
    filename = file.filename or "未命名"
    detected_title = ""
    detected_author = ""
    if filename.lower().endswith(".mobi") or looks_like_mobi(raw):
        try:
            book = parse_mobi(raw)
        except MobiError as exc:
            raise AppError(str(exc)) from exc
        text = book.text
        detected_title = book.title
        detected_author = book.author
    else:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("gbk", errors="ignore")
    name = title.strip() or detected_title.strip() or filename.rsplit(".", 1)[0]
    writer = author.strip() or detected_author.strip()
    info = await _create_import(db, name, text, writer, profile or None)
    if info["job_id"]:
        background.add_task(_run_compile, info["book_id"], info["job_id"], profile or None)
    return info


@router.post("/api/books/{book_id}/recompile")
async def recompile_book(
    book_id: int, background: BackgroundTasks, db: AsyncSession = Depends(get_db)
) -> dict:
    """Re-run extraction on an imported book with the latest prompts/cleanup rules."""
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    if book.is_seed:
        raise AppError("预置世界使用手工校订数据，不支持重新编译")
    if book.status == "COMPILING":
        raise AppError("这本书正在编译中，请稍候")
    if not (book.raw_text or "").strip():
        raise AppError("这本书没有可重新编译的原文")
    book.status = "COMPILING"
    job = CompileJob(book_id=book.id, status="pending", progress=0, step="重新编译排队中", log=[])
    db.add(job)
    await db.commit()
    await db.refresh(job)
    background.add_task(_run_compile, book.id, job.id, None)
    return {"book_id": book.id, "job_id": job.id, "title": book.title}


@router.post("/api/books/{book_id}/cleanup")
async def cleanup_book(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    """Quickly clean characters/briefing of an imported book without re-running the LLM."""
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    if book.is_seed:
        raise AppError("预置世界使用手工校订数据，不支持清洗")
    if book.status == "COMPILING":
        raise AppError("这本书正在编译中，请稍候")
    result = await cleanup_book_characters(db, book)
    return {"book_id": book_id, **result}


@router.get("/api/books/{book_id}/briefing")
async def get_briefing(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    chars = list(
        (await db.execute(select(CharRow).where(CharRow.book_id == book_id).order_by(CharRow.id))).scalars().all()
    )
    acts = list(
        (await db.execute(select(ActRow).where(ActRow.book_id == book_id).order_by(ActRow.idx))).scalars().all()
    )
    data = book.briefing or {}
    if not data:
        data = {
            "you_are": f"你是来到「{book.title}」的调查者，也是这场调查的记录者。",
            "background": book.summary,
            "incident": "",
            "objective": acts[-1].goal if acts else "查明真相。",
            "suspects": [c.name for c in chars],
        }
    act1 = next((a for a in acts if a.idx == 1), acts[0] if acts else None)
    suspects = data.get("suspects") or [c.name for c in chars]
    by_name = {c.name: c for c in chars}
    return {
        "book_id": book.id,
        "title": book.title,
        "author": book.author,
        "profile": book.profile,
        "summary": book.summary,
        "time": data.get("time", ""),
        "place": data.get("place", ""),
        "you_are": data.get("you_are", ""),
        "your_role": data.get("your_role", ""),
        "background": data.get("background", ""),
        "incident": data.get("incident", ""),
        "objective": data.get("objective", ""),
        "companions": [
            {
                "name": c.get("name", ""),
                "role": c.get("role", ""),
                "note": c.get("note", ""),
                "portrait_url": (
                    f"/api/art/side/{book.id}/{quote(c.get('name', ''))}.svg"
                    f"?role={quote(c.get('role', ''))}&note={quote(c.get('note', '')[:40])}"
                ),
            }
            for c in (data.get("companions") or [])
        ],
        "suspects": [
            {
                "name": name,
                "role": (by_name[name].role if name in by_name else "当事人"),
                "appearance": (by_name[name].appearance if name in by_name else "") or "",
                "portrait_url": f"/api/art/portrait/{book.id}/{quote(name)}.svg",
            }
            for name in suspects
        ],
        "player_portrait_url": f"/api/art/player/{book.id}.svg",
        "act_count": len(acts),
        "scene_url": f"/api/art/scene/{book.id}/1.svg",
        "scene": (act1.scene if act1 else "") or "",
        "time_of_day": (act1.time_of_day if act1 else "") or "",
    }


def _svg_response(svg: str) -> Response:
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )


def _art_file(path: Path) -> FileResponse:
    """Serve an uploaded/packed image without stale browser cache."""
    return FileResponse(
        path, media_type=art_media_type(path), headers={"Cache-Control": "no-store"}
    )


async def _art_context(
    db: AsyncSession, book_id: int
) -> tuple[Book, list[CharRow], int, list[dict]]:
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    chars = list(
        (
            await db.execute(
                select(CharRow).where(CharRow.book_id == book_id).order_by(CharRow.id)
            )
        )
        .scalars()
        .all()
    )
    act_count = int(
        (
            await db.execute(
                select(func.count()).select_from(ActRow).where(ActRow.book_id == book_id)
            )
        ).scalar_one()
    )
    companions = list((book.briefing or {}).get("companions") or [])
    return book, chars, act_count, companions


@router.get("/api/books/{book_id}/art")
async def get_book_art(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    book, chars, act_count, companions = await _art_context(db, book_id)
    names = [c.name for c in chars]
    comp_names = [c.get("name", "") for c in companions if c.get("name")]
    status = art_manage.art_status(
        book_id, characters=names, companions=comp_names, act_count=act_count
    )
    return {
        "book_id": book_id,
        "title": book.title,
        "required": status["required"],
        "present": status["present"],
        "missing": status["missing"],
        "looks": art_looks.load_looks(book_id),
        "provider": settings.resolve_llm().provider,
        "wanxiang_url": WANXIANG_URL,
    }


@router.post("/api/books/{book_id}/art/upload")
async def upload_book_art(
    book_id: int,
    files: list[UploadFile] = File(...),
    remove_bg: bool = Form(False),
    db: AsyncSession = Depends(get_db),
) -> dict:
    book, chars, act_count, companions = await _art_context(db, book_id)
    names = [c.name for c in chars]
    comp_names = [c.get("name", "") for c in companions if c.get("name")]
    payload: list[tuple[str, bytes]] = []
    for upload in files:
        payload.append((upload.filename or "upload", await upload.read()))
    result = await asyncio.to_thread(
        art_manage.save_uploads,
        book_id,
        payload,
        characters=names,
        companions=comp_names,
        act_count=act_count,
        book_title=book.title,
        remove_bg=remove_bg,
    )
    return {"book_id": book_id, **result}


class ArtOllamaRequest(BaseModel):
    names: list[str] | None = None


def _look_prompt(name: str, role: str, persona: str, appearance: str) -> str:
    return (
        f"角色：{name}\n身份：{role}\n性格：{persona}\n原始外貌：{appearance}\n"
        "请写一句 40 字以内的中文外貌描述（年龄感、发型、发色、服装、配饰、主色调），"
        "用于程序化 SVG 立绘。"
    )


_LOOK_SCHEMA = {
    "type": "object",
    "properties": {"look": {"type": "string"}},
    "required": ["look"],
}
_LOOK_REJECT = ("用户", "首先", "关键点", "要求我", "描述要", "分析", "作为推理")


def _clean_look(text: str) -> str:
    text = " ".join((text or "").split()).strip("\"'“”‘’ ")
    for prefix in ("外貌描述：", "描述：", "答：", "立绘描述："):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text[:120]


def _parse_look(raw: str) -> str:
    raw = (raw or "").strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            raw = str(data.get("look") or "")
    except Exception:
        pass
    look = _clean_look(raw)
    if len(look) < 6 or any(marker in look for marker in _LOOK_REJECT):
        return ""
    return look


def _fallback_look(name: str, role: str, appearance: str) -> str:
    if appearance and len(appearance.strip()) >= 4:
        return appearance.strip()[:120]
    return f"{role or name}，神情沉静，衣着素净，深色外套"


@router.post("/api/books/{book_id}/art/ollama")
async def generate_ollama_looks(
    book_id: int,
    req: ArtOllamaRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Ollama writes appearance descriptions used by the SVG portraits."""
    _book, chars, _acts, companions = await _art_context(db, book_id)
    wanted = set(req.names) if (req and req.names) else None
    targets: list[tuple[str, str, str, str]] = [
        (c.name, c.role or "", c.persona or "", c.appearance or "") for c in chars
    ]
    for comp in companions:
        name = comp.get("name", "")
        if name:
            targets.append(
                (name, comp.get("role", ""), comp.get("note", ""), comp.get("note", ""))
            )
    targets.append(
        ("你", "调查者", "冷静、善于观察", "短发，礼帽，深色风衣，随身笔记本，手电筒")
    )
    if wanted is not None:
        targets = [t for t in targets if t[0] in wanted]

    spec = settings.resolve_llm()
    looks = art_looks.load_looks(book_id)
    generated: dict[str, str] = {}
    llm = build_client(spec, "npc") if spec.provider != "mock" else None
    try:
        for name, role, persona, appearance in targets:
            look = ""
            if llm is not None:
                try:
                    raw = await llm.complete(
                        _look_prompt(name, role, persona, appearance),
                        system=(
                            "你是推理游戏的美术设定助手。返回 JSON："
                            '{"look": "一句中文外貌描述，40 字以内"}。不要解释。'
                        ),
                        json_schema=_LOOK_SCHEMA,
                        temperature=0.6,
                        num_ctx=1024,
                        keep_alive=spec.keep_alive,
                    )
                    look = _parse_look(raw)
                except Exception as exc:  # noqa: BLE001 - degrade to rule-based look
                    log.warning("ollama look failed for %s: %s", name, exc)
            if not look:
                look = _fallback_look(name, role, appearance)
            looks[name] = look
            generated[name] = look
    finally:
        if llm is not None:
            await llm.aclose()

    art_looks.save_looks(book_id, looks)
    return {
        "book_id": book_id,
        "provider": spec.provider,
        "model": spec.npc_model,
        "generated": generated,
        "looks": looks,
    }


@router.get("/api/art/side/{book_id}/{name}.svg")
async def side_portrait(
    book_id: int, name: str, role: str = "", note: str = "", view: str = "card"
) -> Response:
    override = find_override(book_id, name)
    if override is not None:
        return _art_file(override)
    look = art_looks.load_looks(book_id).get(name)
    svg = render_portrait(
        name=name,
        role=role or "随行人员",
        persona=note,
        appearance=look or note,
        seed_text=f"side:{book_id}:{name}",
        view=view,
    )
    return _svg_response(svg)


@router.get("/api/art/player/{book_id}.svg")
async def player_portrait(book_id: int, view: str = "full") -> Response:
    override = find_override(book_id, "你") or find_override(book_id, "player")
    if override is not None:
        return _art_file(override)
    look = art_looks.load_looks(book_id).get("你")
    svg = render_portrait(
        name="你",
        role="调查者",
        persona="冷静、善于观察",
        appearance=look or "短发，礼帽，深色风衣，随身笔记本，手电筒",
        seed_text=f"player:{book_id}",
        view=view,
    )
    return _svg_response(svg)


@router.get("/api/art/portrait/{book_id}/{name}.svg")
async def character_portrait(
    book_id: int, name: str, view: str = "full", db: AsyncSession = Depends(get_db)
) -> Response:
    char = (
        await db.execute(select(CharRow).where(CharRow.book_id == book_id, CharRow.name == name))
    ).scalar_one_or_none()
    if char is None:
        raise NotFoundError("角色不存在")
    override = find_override(book_id, char.name)
    if override is not None:
        return _art_file(override)
    look = art_looks.load_looks(book_id).get(char.name)
    svg = render_portrait(
        name=char.name,
        role=char.role,
        persona=char.persona,
        appearance=look or char.appearance or "",
        seed_text=f"{book_id}:{char.name}",
        view=view,
    )
    return _svg_response(svg)


@router.get("/api/art/scene/{book_id}/{act_idx}.svg")
async def act_scene(book_id: int, act_idx: int, db: AsyncSession = Depends(get_db)) -> Response:
    act = (
        await db.execute(
            select(ActRow).where(ActRow.book_id == book_id, ActRow.idx == act_idx)
        )
    ).scalar_one_or_none()
    if act is None:
        raise NotFoundError("幕不存在")
    override = find_override(book_id, f"scene_{act_idx}") or find_override(
        book_id, f"{act.scene or 'study'}_{act.time_of_day or 'night'}"
    )
    if override is not None:
        return _art_file(override)
    svg = render_scene(
        scene=act.scene or "study",
        time_of_day=act.time_of_day or "night",
        title=act.title,
        act_idx=act.idx,
        seed=book_id * 17 + act.idx,
    )
    return _svg_response(svg)


@router.get("/api/books/{book_id}/acts")
async def get_book_acts(book_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    acts = list(
        (await db.execute(select(ActRow).where(ActRow.book_id == book_id).order_by(ActRow.idx))).scalars().all()
    )
    beats = list(
        (await db.execute(select(BeatRow).where(BeatRow.book_id == book_id).order_by(BeatRow.id))).scalars().all()
    )
    chars = list(
        (await db.execute(select(CharRow).where(CharRow.book_id == book_id).order_by(CharRow.id))).scalars().all()
    )
    return {
        "book_id": book.id,
        "title": book.title,
        "profile": book.profile,
        "characters": [c.name for c in chars],
        "killer": book.killer or "",
        "solution": book.solution or "",
        "acts": [{"idx": a.idx, "title": a.title, "goal": a.goal, "scene": a.scene, "time_of_day": a.time_of_day} for a in acts],
        "beats": [
            {"id": b.id, "what": b.what, "act_idx": b.act_idx, "is_key": b.is_key, "is_secret": b.is_secret}
            for b in beats
        ],
    }


@router.put("/api/books/{book_id}/acts")
async def update_book_acts(
    book_id: int, req: ActReviewRequest, db: AsyncSession = Depends(get_db)
) -> dict:
    """Human-in-the-loop act review: move beats between acts, rename acts."""
    from collections import Counter

    book = await db.get(Book, book_id)
    if book is None:
        raise NotFoundError("书籍不存在")
    idxs = sorted(a.idx for a in req.acts)
    if idxs != list(range(1, len(idxs) + 1)):
        raise AppError("幕编号必须从 1 开始连续")

    beats = list(
        (await db.execute(select(BeatRow).where(BeatRow.book_id == book_id).order_by(BeatRow.id))).scalars().all()
    )
    if not beats:
        raise AppError("这本书还没有事件，无法校对分幕")

    assignments: dict[int, int] = {}
    for beat in beats:
        target = req.assignments.get(beat.id, beat.act_idx)
        if target not in idxs:
            raise AppError(f"事件 #{beat.id} 指向了不存在的第 {target} 幕")
        assignments[beat.id] = target

    counts = Counter(assignments.values())
    empty = [idx for idx in idxs if counts.get(idx, 0) == 0]
    if empty:
        raise AppError(f"第 {empty[0]} 幕没有任何事件，请把事件移回或将幕合并")

    await db.execute(delete(ActRow).where(ActRow.book_id == book_id))
    for act in req.acts:
        db.add(ActRow(book_id=book_id, idx=act.idx, title=act.title, goal=act.goal, summary=""))

    content_map: dict[str, int] = {}
    for beat in beats:
        beat.act_idx = assignments[beat.id]
        content_map[beat.what] = beat.act_idx

    memories = list((await db.execute(select(Memory).where(Memory.book_id == book_id))).scalars().all())
    for mem in memories:
        if mem.content in content_map:
            mem.act_idx = content_map[mem.content]

    clues = list((await db.execute(select(ClueRow).where(ClueRow.book_id == book_id))).scalars().all())
    for clue in clues:
        hit = next((b.act_idx for b in beats if clue.name and clue.name in b.what), None)
        if hit:
            clue.act_idx = hit

    sessions = list((await db.execute(select(GameSession).where(GameSession.book_id == book_id))).scalars().all())
    for sess in sessions:
        sess.act_idx = max(1, min(sess.act_idx, len(idxs)))

    if req.killer is not None or req.solution is not None:
        chars = list(
            (await db.execute(select(CharRow).where(CharRow.book_id == book_id))).scalars().all()
        )
        names = {c.name for c in chars}
        if req.killer is not None:
            killer = req.killer.strip()
            if killer and killer not in names:
                raise AppError(f"凶手「{killer}」不在当前可审问角色中（死者或未收录角色不能作为凶手）")
            book.killer = killer
            for char in chars:
                char.is_killer = bool(killer) and char.name == killer
        if req.solution is not None:
            book.solution = req.solution.strip()[:2000]

    await db.commit()
    return {"ok": True, "acts": len(idxs), "beats": len(beats), "killer": book.killer or ""}


@router.get("/api/jobs/{job_id}")
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    job = await db.get(CompileJob, job_id)
    if job is None:
        raise NotFoundError("任务不存在")
    return {
        "id": job.id, "book_id": job.book_id, "status": job.status, "progress": job.progress,
        "step": job.step, "message": job.message, "log": job.log,
    }


# ---------------- game sessions ----------------


@router.post("/api/sessions")
async def create_session(req: SessionRequest, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        sid = await svc.create_session(req.book_id)
        return (await svc.get_state(sid)).model_dump()
    finally:
        await svc.aclose()


@router.get("/api/sessions/{session_id}")
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return (await svc.get_state(session_id)).model_dump()
    finally:
        await svc.aclose()


@router.post("/api/sessions/{session_id}/chat")
async def chat(session_id: int, req: ChatRequest, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return (await svc.chat(session_id, req.character, req.text)).model_dump()
    finally:
        await svc.aclose()


@router.post("/api/sessions/{session_id}/search")
async def search(session_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return await svc.search(session_id)
    finally:
        await svc.aclose()


@router.post("/api/sessions/{session_id}/evidence")
async def show_evidence(session_id: int, req: EvidenceRequest, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return (await svc.show_evidence(session_id, req.character, req.code)).model_dump()
    finally:
        await svc.aclose()


@router.post("/api/sessions/{session_id}/advance")
async def advance(session_id: int, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return (await svc.advance(session_id)).model_dump()
    finally:
        await svc.aclose()


@router.post("/api/sessions/{session_id}/guess")
async def guess(session_id: int, req: GuessRequest, db: AsyncSession = Depends(get_db)) -> dict:
    svc = GameService(db)
    try:
        return (await svc.guess(session_id, req.name)).model_dump()
    finally:
        await svc.aclose()


@router.get("/api/sessions/{session_id}/export")
async def export_session(session_id: int, db: AsyncSession = Depends(get_db)) -> PlainTextResponse:
    sess = await db.get(GameSession, session_id)
    if sess is None:
        raise NotFoundError("会话不存在")
    book = await db.get(Book, sess.book_id)
    turns = list(
        (
            await db.execute(
                select(DialogueTurn).where(DialogueTurn.session_id == session_id).order_by(DialogueTurn.id)
            )
        ).scalars().all()
    )
    lines = [
        f"# {book.title if book else '未知作品'} · 审讯记录",
        "",
        f"- 会话：#{session_id}",
        f"- 当前幕：第 {sess.act_idx} 幕",
        f"- 记录条数：{len(turns)}",
        "",
    ]
    for turn in turns:
        who = "你" if turn.role == "player" else (turn.character_name or "NPC")
        lines.append(f"**{who}**：{turn.content}")
        if turn.trace:
            chain = " · ".join(f"[{t.get('step')}] {t.get('detail')}" for t in turn.trace)
            lines.append(f"> {chain}")
        lines.append("")
    return PlainTextResponse(
        "\n".join(lines),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="inkquest-session-{session_id}.md"'},
    )


@router.get("/api/sessions/{session_id}/history")
async def history(session_id: int, db: AsyncSession = Depends(get_db)) -> list[dict]:
    rows = list(
        (
            await db.execute(
                select(DialogueTurn)
                .where(DialogueTurn.session_id == session_id)
                .order_by(DialogueTurn.id)
            )
        ).scalars().all()
    )
    return [
        {"role": r.role, "act_idx": r.act_idx, "character": r.character_name, "content": r.content, "trace": r.trace}
        for r in rows
    ]
