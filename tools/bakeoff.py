"""模型 bake-off：同一篇示例文本，比较不同 profile 的编译耗时与产出规模。

用法:
    python tools/bakeoff.py                 # 串行跑 mock / dev / demo
    python tools/bakeoff.py --profiles mock,dev
    python tools/bakeoff.py --one dev       # 内部使用（隔离环境变量）
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


async def _run(profile: str) -> dict:
    sys.path.insert(0, str(BACKEND))
    from app.compiler.pipeline import BookCompiler
    from app.db.models import Book
    from app.db.session import configure_database, dispose_db, get_session_factory, init_db

    db = ROOT / "bakeoff.db"
    if db.exists():
        db.unlink()
    configure_database(f"sqlite+aiosqlite:///{db.as_posix()}")
    await init_db()
    text = (BACKEND / "data" / "stories" / "ashcroft_manor.txt").read_text(encoding="utf-8")

    async with get_session_factory()() as session:
        book = Book(title="bakeoff", source_hash=f"bakeoff-{profile}", raw_text=text, status="COMPILING")
        session.add(book)
        await session.flush()
        await session.commit()  # release the SQLite write lock before LLM cache writes
        compiler = BookCompiler(profile)
        started = time.perf_counter()
        try:
            bundle = await compiler.compile_text(session, book)
            result = {
                "profile": profile,
                "provider": compiler.spec.provider,
                "model": compiler.spec.compile_model,
                "seconds": round(time.perf_counter() - started, 2),
                "acts": len(bundle.acts),
                "characters": len(bundle.characters),
                "clues": len(bundle.clues),
                "beats": len(bundle.beats),
                "ok": True,
            }
        except Exception as exc:  # noqa: BLE001
            result = {"profile": profile, "ok": False, "error": str(exc)[:200]}
        finally:
            await compiler.aclose()
    await dispose_db()
    if db.exists():
        db.unlink()
    return result


def main() -> None:
    args = sys.argv[1:]
    if "--one" in args:
        profile = args[args.index("--one") + 1]
        print(json.dumps(asyncio.run(_run(profile)), ensure_ascii=False))
        return

    profiles = ["mock", "dev", "demo"]
    if "--profiles" in args:
        profiles = args[args.index("--profiles") + 1].split(",")

    rows = []
    for profile in profiles:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        proc = subprocess.run(
            [sys.executable, __file__, "--one", profile],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        )
        lines = (proc.stdout or "").strip().splitlines()
        try:
            rows.append(json.loads(lines[-1]))
        except Exception:  # noqa: BLE001
            rows.append({"profile": profile, "ok": False, "error": (proc.stderr or "")[-200:]})

    print("| profile | provider | model | 秒 | 幕 | 角色 | 物证 | 事件 |")
    print("|---|---|---|---|---|---|---|---|")
    for row in rows:
        if row.get("ok"):
            print(
                f"| {row['profile']} | {row['provider']} | {row['model']} | {row['seconds']} | "
                f"{row['acts']} | {row['characters']} | {row['clues']} | {row['beats']} |"
            )
        else:
            print(f"| {row['profile']} | — | — | 失败 | — | — | — | — |")


if __name__ == "__main__":
    main()
