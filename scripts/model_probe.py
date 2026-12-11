import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import Settings  # noqa: E402
from app.llm.factory import build_client  # noqa: E402


async def main() -> None:
    spec = Settings(_env_file=None, llm_profile="dev").resolve_llm()
    print("spec:", spec.provider, spec.compile_model, "think=", spec.think, "keep_alive=", spec.keep_alive)
    client = build_client(spec, "compile", None)
    try:
        text = await client.complete(
            "只输出 JSON：{\"ok\": true, \"who\": \"严伯\"}",
            json_schema={
                "type": "object",
                "properties": {"ok": {"type": "boolean"}, "who": {"type": "string"}},
                "required": ["ok", "who"],
            },
            temperature=0.1,
        )
        print("RAW:", repr(text[:400]))
    except Exception as exc:  # noqa: BLE001
        print("ERROR:", type(exc).__name__, str(exc)[:500])
    finally:
        await client.aclose()


asyncio.run(main())
