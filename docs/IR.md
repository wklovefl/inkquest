# IR 规范：WorldBundle

作者无关的中间表示（Intermediate Representation）。核心原则：

> **chapters / scenes / beats 忠实于原文；acts 是游戏化投影。**

```
WorldBundle
├─ book        title, author, language, profile, summary, killer, solution
├─ chapters[]  作者原始章节标题（不重写、不合并）
├─ scenes[]    最小叙事单元：chapter_idx / place / time_hint / pov / summary
├─ beats[]     原子事实：who[] / what / when_hint / where / is_secret / is_key / act_idx
├─ acts[]      游戏幕：idx / title / goal / summary / beat_count
├─ characters[]name / aliases[] / role / persona / speech_style / secrets[]
│   └─ secret  content / act_idx / evidence_code / trust_threshold
├─ clues[]     code / name / description / room / act_idx / is_key / holder
└─ relations[] src / dst / rel_type / note / act_idx
```

## 为什么这样分层

| 层 | 换作家时是否变化 | 说明 |
|---|---|---|
| chapters | 不变 | 原作结构，永远保留，便于回溯与人工校对 |
| beats | 不变 | 原子事件，抽取产物；可被任意策略复用 |
| acts | **变** | 由 `StagePlanner` 依据风格画像投影，是玩家看到的“幕” |
| memories | 不变 | 由 beats + secrets 生成，按 `act_idx` 做物理隔离 |

## 三道记忆闸门

```sql
memories(
  character_name, act_idx, kind,          -- public / private / rumor
  content, clue_code, trust_threshold
)
```

1. `act_idx <= session.current_act` —— 物理隔离，未来剧情不进入上下文；
2. `kind='private'` 且 `trust >= trust_threshold` —— 信任门；
3. `kind='private'` 且 `clue_code ∈ 玩家证据袋` —— 证据门。

## 示例（节选）

```json
{
  "title": "灰烬庄园的午夜钟声",
  "profile": "closed_circle",
  "killer": "严伯",
  "acts": [{"idx": 1, "title": "序幕 · 雪夜齐聚", "goal": "观察三位当事人"}],
  "characters": [{
    "name": "严伯",
    "role": "庄园管家",
    "secrets": [{"content": "午夜前我进过书房", "act_idx": 2,
                 "evidence_code": "C08", "trust_threshold": 65}]
  }],
  "clues": [{"code": "C09", "name": "药箱锁扣的划痕", "act_idx": 1, "is_key": true}]
}
```

## 分幕风格（ActProfile）

| Profile | 判定信号 | 切分依据 |
|---|---|---|
| `closed_circle` | 单一时间线、命案 1~3 起 | 命案/发现/揭示等关键事件 |
| `multi_thread` | 多叙述者、时间跳跃、章节以人名/日期命名 | (POV, 时间片) 网格 + 揭示度 |
| `episodic` | 短篇集、独立案件、固定主角 | 每个案件 = 一幕 |

切分使用**带约束的动态规划**：最大化各幕信息量均衡（事件权重 = 1 + 3×secret + 4×key），
并奖励在关键事件之后切分。整个过程与模型无关，可复现、可单测（`test_stage_planner.py`）。
