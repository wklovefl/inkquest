from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.db.migrate import ensure_columns
from app.db.seed import load_seeds
from app.db.session import dispose_db, get_engine, get_session_factory, init_db

log = get_logger(__name__)
STATIC_DIR = settings.backend_dir / "app" / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    await init_db()
    await ensure_columns(get_engine())
    async with get_session_factory()() as session:
        seeded = await load_seeds(session)
        if seeded:
            log.info("loaded %s seed bundle(s)", seeded)
    spec = settings.resolve_llm()
    log.info("InkQuest ready · profile=%s provider=%s compile=%s npc=%s",
             settings.llm_profile, spec.provider, spec.compile_model, spec.npc_model)
    yield
    await dispose_db()


app = FastAPI(
    title="InkQuest · 墨案",
    description="把推理小说编译成可审问世界的本地 AI 引擎",
    version="1.3.0",
    lifespan=lifespan,
)
register_exception_handlers(app)
app.include_router(router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
