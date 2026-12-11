from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.compiler.pipeline import persist_bundle, sha256_text
from app.core.config import settings
from app.core.logging import get_logger
from app.db.models import Book
from app.domain.schemas import WorldBundle

log = get_logger(__name__)


async def load_seeds(session: AsyncSession) -> int:
    """Load pre-compiled bundles so the app is playable with zero model calls."""
    seed_dir = settings.seed_path
    if not seed_dir.exists():
        return 0
    loaded = 0
    for path in sorted(seed_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            bundle = WorldBundle.model_validate(data["bundle"])
            text = data.get("source_text", "")
        except Exception as exc:  # noqa: BLE001
            log.warning("skip seed %s: %s", path.name, exc)
            continue
        source_hash = sha256_text(f"seed:{path.name}:{bundle.title}")
        exists = (
            await session.execute(select(Book).where(Book.source_hash == source_hash))
        ).scalar_one_or_none()
        if exists is not None:
            continue
        book = Book(
            title=bundle.title, author=bundle.author, source_hash=source_hash,
            raw_text=text, status="READY", profile=bundle.profile, summary=bundle.summary,
            killer=bundle.killer, solution=bundle.solution,
            char_count=len(text), is_seed=True,
        )
        session.add(book)
        await session.flush()
        await persist_bundle(session, book, bundle)
        loaded += 1
        log.info("seeded book #%s %s", book.id, book.title)
    return loaded
