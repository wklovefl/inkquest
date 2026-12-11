"""Deterministic act planning.

The model never decides act boundaries (that would be unreproducible across
authors). It only extracts atomic beats; this module projects beats onto
3-6 playable acts with a constrained DP that maximises information balance
and prefers cutting right after key events (a death, a discovery, a reveal).
"""
from __future__ import annotations

import math

from app.domain.schemas import Act, ActProfile, Beat

ACT_TITLES: dict[str, list[str]] = {
    "closed_circle": ["序幕 · 众人齐聚", "第一幕 · 异变", "第二幕 · 迷雾", "第三幕 · 逼近", "第四幕 · 对峙", "终幕 · 真相"],
    "multi_thread": ["序章 · 各自的讲述", "第一幕 · 交叉证词", "第二幕 · 时间缝隙", "第三幕 · 拼图", "终幕 · 汇流"],
    "episodic": ["案件一", "案件二", "案件三", "案件四", "案件五", "案件六"],
}
INF = float("inf")


def _weight(beat: Beat) -> int:
    return 1 + (3 if beat.is_secret else 0) + (4 if beat.is_key else 0)


def target_act_count(n_beats: int, profile: ActProfile) -> int:
    if n_beats <= 2:
        return 1
    base = round(n_beats / 5) + 1
    lo, hi = (3, 5) if profile == "multi_thread" else (3, 6)
    return max(lo, min(hi, base)) if n_beats >= 6 else 2


def detect_profile(text: str, chapter_titles: list[str], beats: list[Beat]) -> ActProfile:
    """Heuristic style profiler (no model): explainable and testable."""
    multi_signals = sum(
        1
        for kw in ("叙述", "手记", "日记", "信件", "三年前", "十年前", "同一时间", "与此同时")
        if text.count(kw) >= 2
    )
    name_titles = 0
    for t in chapter_titles:
        cleaned = t.strip("第章节回幕0123456789 、·")
        if 2 <= len(cleaned) <= 6:
            name_titles += 1
    key_ratio = sum(1 for b in beats if b.is_key) / max(1, len(beats))
    if multi_signals >= 2 or (name_titles >= 2 and len(chapter_titles) >= 3):
        return "multi_thread"
    if len(beats) >= 12 and key_ratio < 0.12:
        return "episodic"
    return "closed_circle"


def plan_acts(beats: list[Beat], profile: ActProfile = "closed_circle", target: int | None = None) -> list[Act]:
    """Assign ``act_idx`` in place and return the act list."""
    n = len(beats)
    if n == 0:
        return [Act(idx=1, title=ACT_TITLES[profile][0], goal="探索场景，寻找线索。", summary="")]
    k = target or target_act_count(n, profile)
    k = max(1, min(k, n))

    weights = [_weight(b) for b in beats]
    prefix = [0]
    for w in weights:
        prefix.append(prefix[-1] + w)
    total = prefix[-1]

    dp = [[INF] * (n + 1) for _ in range(k + 1)]
    cut = [[0] * (n + 1) for _ in range(k + 1)]
    dp[0][0] = 0.0
    for j in range(1, k + 1):
        ideal = total * j / k
        for i in range(j, n + 1):
            for p in range(j - 1, i):
                seg = prefix[i] - prefix[p]
                cost = dp[j - 1][p] + (seg - ideal) ** 2
                if i < n and beats[i - 1].is_key:
                    cost -= 6.0  # reward cutting right after a pivotal event
                if cost < dp[j][i]:
                    dp[j][i] = cost
                    cut[j][i] = p

    bounds = [n]
    i = n
    for j in range(k, 0, -1):
        i = cut[j][i]
        bounds.append(i)
    bounds.reverse()  # [0, b1, ..., n]

    acts: list[Act] = []
    titles = ACT_TITLES[profile]
    for idx in range(k):
        s, e = bounds[idx], bounds[idx + 1]
        if e <= s:
            continue
        seg = beats[s:e]
        for b in seg:
            b.act_idx = idx + 1
        key = next((b for b in seg if b.is_key), seg[0])
        goal = f"查清：{key.what[:26]}" if key.is_key else "搜集线索，推进调查。"
        summary = "；".join(b.what[:30] for b in seg[:3])
        acts.append(
            Act(
                idx=idx + 1,
                title=titles[idx] if idx < len(titles) else f"第{idx + 1}幕",
                goal=goal,
                summary=summary,
                beat_count=len(seg),
            )
        )
    if not acts:  # pragma: no cover - defensive
        beats[0].act_idx = 1
        acts = [Act(idx=1, title=titles[0], goal="探索场景。", beat_count=1)]
    return acts


def assign_clue_acts(clues: list, beats: list[Beat]) -> None:
    """Clue becomes available in the act where it is first mentioned."""
    act_count = max((b.act_idx for b in beats), default=1)
    for i, clue in enumerate(clues):
        hit = next((b.act_idx for b in beats if clue.name and clue.name in b.what), None)
        if hit:
            clue.act_idx = hit
        else:
            clue.act_idx = min(act_count, max(1, math.ceil((i + 1) * act_count / max(1, len(clues)))))
