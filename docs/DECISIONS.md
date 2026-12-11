# 架构决策记录（ADR）

## ADR-001：SQLite 开发 / PostgreSQL 交付，一套代码

- **背景**：作业要求关系数据库与 Docker Compose；单人开发需要零配置。
- **决策**：只通过 `DATABASE_URL` 切换；数据模型只用两库通用类型（String/Text/Integer/
  Boolean/DateTime/JSON）；不使用 `now()` 之类方言默认值。
- **代价**：无法使用 JSONB 专用查询；可接受（检索在 Python 层做）。

## ADR-002：模型档位（profile）而不是散落的环境变量

- **背景**：8GB 显存机器需要“日常小模型 / 演示大模型 / 云端 / 离线”四种形态。
- **决策**：`LLM_PROFILE ∈ {dev, demo, api, mock}` 由 `Settings.resolve_llm()` 解析成
  `LLMSpec(provider, compile_model, npc_model, keep_alive, think, num_ctx)`。
  编译与对话**分角色**选模型；`keep_alive=0` 默认用完即卸，保护游戏/工作显存。
- **代价**：多一层解析，但换来可测试的配置（`test_config.py` 五个断言）。

## ADR-003：分幕不交给模型

- **背景**：不同作家（阿加莎式封闭圆 / 东野式多线 / 单元剧）幕的定义完全不同；
  让模型直接输出“幕”不可复现，也无法测试。
- **决策**：模型只做原子事件抽取（JSON Schema 约束）；`StagePlanner` 用约束 DP 投影 3~6 幕，
  并提供 `closed_circle / multi_thread / episodic` 三种策略与统计式风格画像。
- **代价**：切分质量受事件抽取质量影响；用 gold 集 + 人工校对页（Roadmap v1.1）兜底。

## ADR-004：三道物理闸门防剧透

- **决策**：① `memories.act_idx <= 当前幕` 物理隔离；② 秘密需信任阈值；
  ③ 秘密需对应物证；另有输入端与输出端守卫做二次校验。
- **代价**：NPC 可能显得“知道得少”；这正是设计目标（角色只活在当下）。

## ADR-005：前端零构建（v1）

- **背景**：单人 + 时间受限，npm 依赖与构建失败风险高。
- **决策**：原生 ES Module + SVG 关系图，由 FastAPI 直接托管；v1.4 再迁移 Vue3。
- **代价**：缺少组件生态；但换来 Docker 镜像更小、启动更快、离线可用。

## ADR-007：NPC 输出必须经过“台净化”

- **背景**：qwen3:4b 即使 `think=false` 仍会把“作为角色/当前状态/用户问…”当正文输出，
  直接展示会毁掉沉浸感。
- **决策**：三层兜底：① few-shot 台词示例；② `sanitize_reply()` 按句子/标记清洗，
  优先提取最长引号台词；③ 清洗后不足 6 字或复述玩家问题 → 回退模板台词，
  并在 trace 里标注 `[清洗]`，让答辩时能解释“这是有意的兜底，不是模型坏掉”。
- **代价**：4B 的“演技”会被削弱；要更好效果请用 8B 或云端 API（架构不变）。

## ADR-008：SQLite 开 WAL，缓存永不阻塞主流程

- **背景**：后台编译与缓存写入使用两个连接，SQLite 默认 journal 模式下出现
  `database is locked`，导致抽取静默降级（真实模型实测发现）。
- **决策**：SQLite 连接启用 `journal_mode=WAL` + `busy_timeout=30s`；
  `CachedLLMClient` 的读写异常一律吞掉（缓存是优化，不是正确性依赖）。
- **代价**：多出 `-wal/-shm` 文件（已加入 `.gitignore`）；换 Postgres 后不再需要。

## ADR-006：本地 LLM 必须绕过系统代理

- **背景**：Windows 上安装了 VPN/代理（127.0.0.1:7890），httpx 会把 `localhost:11434`
  的请求也送进代理，返回 502。
- **决策**：`OllamaClient` 使用 `trust_env=False`；OpenAI 兼容客户端仅在远端地址时启用代理。
