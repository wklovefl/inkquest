"""结构化抽取评测：规则引擎 vs 手工标注的 gold 世界包。

用法:
    python tools/eval_extraction.py
    python tools/eval_extraction.py --profile demo   # 需要 Ollama
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


def _norm(s: str) -> str:
    return s.replace(" ", "").replace("·", "").strip()


def main_sync() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="mock", help="mock / dev / demo")
    parser.add_argument("--story", default="ashcroft_manor")
    args = parser.parse_args()

    story_path = BACKEND / "data" / "stories" / f"{args.story}.txt"
    seed_path = BACKEND / "data" / "seed" / f"{args.story}.json"
    text = story_path.read_text(encoding="utf-8")
    gold = json.loads(seed_path.read_text(encoding="utf-8"))["bundle"]

    os.environ["LLM_PROFILE"] = args.profile
    from app.db.cache_repo import LLMCacheRepo
    from app.domain.schemas import CharacterCard, ClueCard
    from app.compiler import heuristics

    if args.profile == "mock":
        chars = heuristics.extract_characters(text)
        clues = heuristics.extract_clues(text)
    else:
        from app.compiler.extractors import extract_characters, extract_clues
        from app.compiler.chunker import chunk_text
        from app.core.config import Settings
        from app.llm.factory import build_client

        spec = Settings(_env_file=None, llm_profile=args.profile).resolve_llm()
        client = build_client(spec, "compile", LLMCacheRepo())

        async def run() -> tuple[list[CharacterCard], list[ClueCard]]:
            cs: list[CharacterCard] = []
            cl: list[ClueCard] = []
            for chunk in chunk_text(text):
                cs.extend(await extract_characters(client, chunk, [c.name for c in cs]))
                cl.extend(await extract_clues(client, chunk))
            await client.aclose()
            return cs, cl

        chars, clues = asyncio.run(run())

    gold_chars = {_norm(c["name"]) for c in gold["characters"]}
    gold_clues = {_norm(c["name"]) for c in gold["clues"]}
    pred_chars = {_norm(c.name) for c in chars}
    pred_clue_text = _norm(" ".join(c.name + (c.description or "") for c in clues))

    def prf(pred: set[str], gold_set: set[str]) -> tuple[float, float, float]:
        hit = len(pred & gold_set)
        p = hit / len(pred) if pred else 0.0
        r = hit / len(gold_set) if gold_set else 0.0
        f = 2 * p * r / (p + r) if (p + r) else 0.0
        return p, r, f

    # 物证用“关键词命中”评估：规则引擎产出的是窗口摘要而非人工命名
    stop = {"的了", "的是", "上的", "里的"}
    clue_hits = set()
    for name in gold_clues:
        grams = {name[i:i + 2] for i in range(len(name) - 1)} - stop
        if any(g in pred_clue_text for g in grams):
            clue_hits.add(name)

    print(f"引擎: {args.profile} | 文本: {story_path.name} ({len(text)} 字)")
    print("| 类别 | gold | 预测 | 命中 | P | R | F1 |")
    print("|---|---|---|---|---|---|---|")
    p, r, f = prf(pred_chars, gold_chars)
    print(f"| 角色 | {len(gold_chars)} | {len(pred_chars)} | {len(pred_chars & gold_chars)} | {p:.0%} | {r:.0%} | {f:.2f} |")
    p = len(clue_hits) / len(clues) if clues else 0.0
    r = len(clue_hits) / len(gold_clues) if gold_clues else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    print(f"| 物证(关键词) | {len(gold_clues)} | {len(clues)} | {len(clue_hits)} | {p:.0%} | {r:.0%} | {f:.2f} |")
    print("\n漏抽角色:", sorted(gold_chars - pred_chars))
    print("多抽角色:", sorted(pred_chars - gold_chars))
    print("漏抽物证:", sorted(gold_clues - clue_hits))


if __name__ == "__main__":
    main_sync()
