"""环境自检：python / 依赖 / 种子 / 数据库 / Ollama。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402

ok = True


def line(label: str, good: bool, detail: str = "") -> None:
    global ok
    ok = ok and good
    print(f"[{'OK ' if good else 'FAIL'}] {label}{(' — ' + detail) if detail else ''}")


line("Python >= 3.12", sys.version_info >= (3, 12), sys.version.split()[0])

try:
    import fastapi, pydantic, sqlalchemy

    line("依赖已安装", True, f"fastapi {fastapi.__version__} / pydantic {pydantic.VERSION} / sqlalchemy {sqlalchemy.__version__}")
except Exception as exc:  # noqa: BLE001
    line("依赖已安装", False, str(exc))

seeds = sorted((ROOT / "backend" / "data" / "seed").glob("*.json"))
line("预置世界", len(seeds) >= 1, f"{len(seeds)} 本：{', '.join(p.stem for p in seeds)}")

db = ROOT / "inkquest.db"
line("数据库文件", True, f"{db.name} {'已存在' if db.exists() else '（首次启动时创建）'}")

try:
    from app.core.config import settings

    spec = settings.resolve_llm()
    line("模型档位", True, f"profile={settings.llm_profile} provider={spec.provider} "
                          f"compile={spec.compile_model} npc={spec.npc_model} keep_alive={spec.keep_alive}")
except Exception as exc:  # noqa: BLE001
    line("模型档位", False, str(exc))
    spec = None

if spec is not None and spec.provider == "ollama":
    try:
        with httpx.Client(base_url=spec.base_url, timeout=3, trust_env=False) as client:
            tags = client.get("/api/tags").json()
        names = [m["name"] for m in tags.get("models", [])]
        has = any(n.split(":")[0] == spec.compile_model.split(":")[0] for n in names)
        line("Ollama 可达", True, f"{spec.base_url} · 已装 {len(names)} 个模型")
        line("编译模型已拉取", has, spec.compile_model)
    except Exception as exc:  # noqa: BLE001
        line("Ollama 可达", False, f"{spec.base_url} 无响应：{str(exc)[:60]}（可切回 LLM_PROFILE=mock）")
else:
    line("Ollama 检查", True, "当前为 mock/api 档位，跳过")

print("\n结论：", "环境就绪，可以启动。" if ok else "存在未通过项，请按上面提示处理。")
raise SystemExit(0 if ok else 1)
