# 架构说明

## 1. 分层

```
┌─────────────────────────── 浏览器（零构建 SPA） ───────────────────────────┐
│  书架 / 导入进度 / 三栏审讯 / SVG 关系图 / Agent 决策日志                  │
└───────────────▲──────────────────────────────────────────▲────────────────┘
                │ REST (JSON)                              │ 静态资源
┌───────────────┴──────────────────────────────────────────┴────────────────┐
│ FastAPI (app/api/routes.py)                                               │
│  ├─ /api/books*      书架与导入（后台编译任务 + 进度轮询）                 │
│  ├─ /api/sessions*   会话、审问、搜证、出示、推进、指认                    │
│  └─ /api/admin/llm*  预热 / 释放显存                                      │
└───────┬───────────────────────────────┬──────────────────────────────────┘
        │                               │
┌───────▼────────────┐        ┌─────────▼──────────────┐
│ compiler           │        │ game                   │
│ Chunker            │        │ GameService (Facade)   │
│ Extractors (LLM)   │        │ ├─ MemoryRetriever     │
│ Heuristics (mock)  │        │ ├─ Guardrail           │
│ StagePlanner (DP)  │        │ └─ NpcAgent            │
│ BookCompiler       │        │   (LLM / 模板)          │
└───────┬────────────┘        └─────────┬──────────────┘
        │                               │
┌───────▼───────────────────────────────▼──────────────┐
│ llm: LLMClient(ABC) ← Ollama / OpenAI相容 / Mock     │
│      ↑ CachedLLMClient (Decorator, prompt-hash)      │
└───────┬──────────────────────────────────────────────┘
        │
┌───────▼──────────────────────────────────────────────┐
│ db: SQLAlchemy 2.0 (SQLite 开发 / PostgreSQL 交付)   │
│     books / chapters / acts / characters / clues /   │
│     beats / relations / memories / sessions /        │
│     npc_states / player_evidence / dialogue_turns /  │
│     llm_cache / compile_jobs                         │
└──────────────────────────────────────────────────────┘
```

## 2. 编译数据流

1. `POST /api/books/import` → 写 `books(status=COMPILING)` + `compile_jobs`；
2. `BackgroundTasks` 启动 `BookCompiler.compile_text()`；
3. 章节切分 → 段落感知切片（2500 字，150 字重叠）；
4. 每片：角色 / 物证 / 事件抽取（离线走规则，在线走 JSON Schema 约束解码）；
5. 跨片归并：姓名与别名合并、事件去重、物证编号；
6. `StagePlanner`：按事件权重做约束 DP，切 3~6 幕，回填 `beat.act_idx`；
7. 物证按首次出现分幕；角色秘密绑定物证与信任阈值；
8. `persist_bundle()`：清旧数据 → 写新世界 → 写记忆 → `status=READY`；
   每步更新 `compile_jobs.progress` 供前端轮询。

## 3. 运行时数据流

```
玩家提问
  → Guard.check_input（剧透 / 元问题 → 人设挡回，不进检索）
  → MemoryRetriever.visible（act 锁 → 信任门 → 证据门 → 关键词重排）
  → trust/panic 变化（语气、证据）
  → NpcAgent（在线：LLM + system prompt；离线：模板）
  → Guard.check_output（未来物证名泄露 → 重写/兜底）
  → 落 dialogue_turns（含 trace），返回回复 + 决策链
```

## 4. 缓存

| 层 | Key | 存储 | 作用 |
|---|---|---|---|
| 编译缓存 | `sha256(raw_text)` | `books.source_hash` | 同文重导秒级返回 |
| LLM 响应缓存 | `sha256(provider,model,system,prompt,schema,temp,seed)` | `llm_cache` | 重复抽取/对话零成本 |
| 检索 | 查询词 | 进程内 | 可选，减少重复排序 |

## 5. 失败与降级

| 失败点 | 行为 |
|---|---|
| Ollama 未启动 / 超时 | 抽取降级为规则引擎；对话降级为模板，接口不 500 |
| 模型输出非 JSON | 追加错误提示重试 1 次 → 仍失败则规则兜底并记日志 |
| 文本过短 / 过长 | 400 错误 + 中文提示 |
| `LLM_PROFILE=api` 但未填 Key | 自动降级为 mock，服务仍可启动 |
| 编译异常 | `books.status=FAILED`，job 记录错误，书架显示失败态 |
