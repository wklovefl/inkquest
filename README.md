# InkQuest · 墨案

> 把一篇推理小说编译成一个**可审问、不剧透**的交互世界。

[![CI](https://img.shields.io/badge/CI-ruff%20%2B%20pytest-brightgreen)](.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

上传一篇小说（TXT/MD，建议 ≤ 6000 字/章），本地开源模型会把它编译成
**角色卡 · 分幕时间线 · 物证 · 人物关系**；随后你以第一人称审问角色。
每个角色只知道自己“此刻”该知道的事——你问不出结局。

- **默认离线**：Ollama + `qwen3:4b`（开发）/ `qwen3:8b`（演示），不填任何 API Key。
- **零模型也能玩**：内置 `mock` 引擎与预编译世界包，`git clone` 后立即可玩。
- **可选云端**：`LLM_PROFILE=api` 接任意 OpenAI 兼容服务（DeepSeek/Qwen/GPT…）。
- **可量化**：92 条 pytest、防剧透 A/B 脚本、编译缓存与模型 bake-off 工具。

> 评审/答辩：先看 [`docs/CHECKLIST.md`](docs/CHECKLIST.md)（5 分钟路径 + 评分点证据映射）。
> 立绘画风与 Prompt：[`docs/ART_BIBLE.md`](docs/ART_BIBLE.md)。

---

## 界面

| 牛皮纸前情提要（时间 / 地点 / 身份 / 案件 / 嫌疑人） | 场景舞台：所有角色在场，光环 = 有新对话 |
|---|---|
| ![前情提要](docs/assets/briefing.png) | ![舞台](docs/assets/stage.png) |
| **点击角色 → 镜头聚焦 + 对话抽屉** | **全屏记录：前情 + 全部对话回放** |
| ![聚焦](docs/assets/focus.png) | ![记录](docs/assets/log.png) |
| **指认凶手（证据不足会被驳回）** | **分幕校对 · 人工校正（保存后重算）** |
| ![指认](docs/assets/accuse.png) | ![校对](docs/assets/review.png) |
| **书架 · 三本跨风格预置世界** | **出示物证 · 解锁秘密（慌张 +25）** |
| ![书架](docs/assets/shelf.png) | ![物证](docs/assets/evidence.png) |

> 截图中的 `[清洗]` 是有意设计的兜底：小模型偶尔把思考过程当台词，系统会清洗并回退模板，
> 保证演示不崩（见 `docs/DECISIONS.md` ADR-007）。
>
> 《灰烬庄园》《雾港三封信》《雨夜事务所》均已内置 **水彩版画美术包**（立绘 + 多幕场景，去背/统一画布/WebP）。
>
> 想要自定义立绘？点右上角 **🎨 通义万相生成立绘 ↗** 去生成，回到书架点某本书的 **导入立绘**，按角色名/scene_N
> 上传即可自动规范化并刷新 manifest；不想用外部立绘时，点弹窗里的 **用 Ollama 生成立绘（SVG）**——
> Ollama 生成外貌设定，再由内置 SVG 渲染器绘制（Ollama 是文本模型，不直接出位图）。
> 其余书籍默认使用**程序化 SVG**（离线、确定性），详见 [`docs/ART.md`](docs/ART.md)。

### 立绘：可选，由你决定

主页面右上角 **🎨 通义万相生成立绘 ↗** 直接打开通义万相；生成后在书架点某本书的 **导入立绘**，
按弹窗列出的角色名 / `scene_N` 上传（自动转 900×1200 / 1600×900 WebP 并刷新 manifest）。
不想用外部图时，点弹窗里的 **用 Ollama 生成立绘（SVG）**，由 Ollama 写外貌设定、内置渲染器绘制 SVG。

![导入立绘弹窗](docs/assets/art-modal.png)

## 1. 它不是“聊天套壳”：三条硬约束

| 问题 | 常见做法 | InkQuest 的做法 |
|---|---|---|
| NPC 剧透结局 | 把全书塞进 prompt，祈祷模型不说 | **物理隔离**：`memories.act_idx <= 当前幕` 才进入上下文 |
| 角色乱编 | 靠 system prompt 约束 | **证据/信任门控**：秘密需出示物证或刷信任才解锁 |
| 分幕靠模型自由发挥 | 每次结果都不一样，无法测试 | **确定性分幕**：模型只抽原子事件，程序用带约束的动态规划切 3~6 幕 |
| 长篇小说 | 一次喂给模型导致张冠李戴 | 章节切分 + 分段抽取 + 别名归并 |

```
文本 → 章节 → 切片 → 角色/线索/事件抽取（JSON Schema 约束）
     → 归并去重 → 确定性分幕 → 落库（SQLite / PostgreSQL）
玩家提问 → 输入守卫 → 记忆闸门（幕/信任/证据） → NPC 决策 → 输出守卫 → 回复
```

## 2. 快速开始

### 2.1 本机（Windows / macOS / Linux）

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt

# 零模型先跑通（默认 .env 就是 mock）
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

打开 <http://127.0.0.1:8000>，点书架上的《灰烬庄园的午夜钟声》即可游玩。

### 2.1.1 释放 8000 端口（重启前必看）

端口被旧进程占用时，`uvicorn` 会报 `[Errno 10048] error while attempting to bind on address`。先释放再重启：

**Windows PowerShell**

```powershell
# 1) 查看占用 8000 的进程
Get-NetTCPConnection -LocalPort 8000 -State Listen

# 2) 释放端口：结束所有监听 8000 的进程
Get-NetTCPConnection -LocalPort 8000 -State Listen |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }

# 3) 确认已释放（没有输出即成功）
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
```

**macOS / Linux**

```bash
lsof -i :8000 -sTCP:LISTEN -t | xargs -r kill -9
```

释放后重新执行 2.1 的 `uvicorn` 命令（或 `scripts/dev.ps1`）。

### 2.2 接本地开源模型（作业合规路径）

```bash
winget install -e --id Ollama.Ollama      # 或 https://ollama.com/download
ollama pull qwen3:4b                      # 日常（≈2.5GB）
ollama pull qwen3:8b                      # 演示（≈5.2GB）
```

把 `.env` 改成：

```dotenv
LLM_PROFILE=dev      # qwen3:4b + keep_alive=0，用完即释放显存
# LLM_PROFILE=demo   # qwen3:8b 编译 + qwen3:4b 对话，keep_alive=10m
```

重启服务后，`/api/health` 会显示 `provider=ollama`。

### 2.3 Docker Compose 一键启动

```bash
docker compose up -d --build
# 首次需要拉模型（可选，4.7GB）
docker compose --profile models up model-pull
```

访问 <http://localhost:8080>。未拉模型时仍可玩预置世界（`LLM_PROFILE=mock` 或种子数据）。

> 国内网络若 pip 卡住，可加镜像源构建：
> ```powershell
> $env:PIP_INDEX_URL = "https://mirrors.aliyun.com/pypi/simple/"
> docker compose build
> ```
>
> Windows + 8GB 显卡建议用“容器只跑 API、模型用本机 Ollama”：
> ```powershell
> setx OLLAMA_HOST 0.0.0.0:11434    # 重启 Ollama
> docker compose -f docker-compose.host-ollama.yml up -d --build
> ```
> Docker 的安装位置、磁盘占用、常见问题见 [`docs/DEPLOY.md`](docs/DEPLOY.md)。

## 3. 模型档位与显存

| Profile | 编译 | 对话 | keep_alive | 显存 | 用途 |
|---|---|---|---|---|---|
| `mock`（默认） | 规则抽取 | 模板 | — | 0 | 开箱即玩 / CI / 无 GPU 评委机 |
| `dev` | qwen3:4b | qwen3:4b | 0（用完即卸） | 模型 3.2GB / 实测显存 4.2GB | 日常开发 |
| `demo` | qwen3:8b | qwen3:8b | 10m | 模型 5.6GB / 实测显存 6.5GB | 路演/答辩（话术最好） |
| `api` | 云端模型 | 云端模型 | — | 0 | 边玩游戏边编译 |

> 8GB 显存（RTX 4060 Laptop）实测：`qwen3:8b` Q4 权重 5.2GB + KV ≈0.6GB + 开销，刚好卡住；
> 打 3A 前执行 `scripts/game_mode.ps1`（`ollama stop` + `docker compose down`），
> 或直接切 `LLM_PROFILE=api` 让本地零占用。`ollama ps` / `nvidia-smi` 可查占用。

## 4. 怎么玩

预置书架（全部原创、离线可玩，用于验证跨作家分幕）：

| 书名 | 叙事骨架 | 幕数 | 角色 | 物证 | 验证点 |
|---|---|---|---|---|---|
| 灰烬庄园的午夜钟声 | `closed_circle` | 3 | 3 | 10 | 阿加莎式封闭圆：单一时间线、连续揭示 |
| 雾港三封信 | `multi_thread` | 5 | 3 | 7 | 东野式多叙述者：书信体、时间线交错 |
| 雨夜事务所 | `episodic` | 3 | 4 | 5 | 单元剧：两案并案 |

1. **书架**：选一本预置书 → 先读**牛皮纸前情提要**（时间 / 地点 / 你的身份 / 案件 / 嫌疑人立绘），再点「开始调查」。
2. **场景舞台**：所有角色站在案发现场里，头顶光环表示有新对话；点击角色 → 镜头聚焦 + 对话抽屉。
   右栏实时打印 Agent 决策链：
   `[感知] → [记忆闸门] → [记忆检索] → [决策] → [守卫]`。
3. **出示物证**：搜到的物证在左栏，点击即向当前角色出示；命中秘密会解锁记忆并推高慌张。
4. **推进分幕**：每一幕解锁新的记忆与物证；最后“指认凶手”结算真相。
5. **分幕校对**（书架卡片「校对」）：AI 自动分幕 → 人工把事件拖到正确的幕 / 改幕名，
   保存后 `beats.act_idx`、记忆与物证分幕全部重算。这是“AI 辅助 + 人可干预”的兜底。

---

## 5. 架构

```
backend/app/
├─ domain/schemas.py     # IR：WorldBundle / Chapter / Scene / Beat / Act / Character / Clue
├─ compiler/
│  ├─ chunker.py         # 章节切分 + 段落感知切片
│  ├─ extractors.py      # LLM 抽取（JSON Schema + Pydantic 校验 + 一次自修复重试）
│  ├─ heuristics.py      # 离线规则抽取（mock 引擎 / 模型失败兜底）
│  ├─ stage_planner.py   # 确定性分幕：约束 DP + 风格画像（封闭圆/多线/单元剧）
│  └─ pipeline.py        # Facade：切片→抽取→归并→分幕→落库
├─ game/
│  ├─ memory.py          # 三道闸：幕锁 / 信任门 / 证据门
│  ├─ guard.py           # 输入守卫（剧透/元问题）+ 输出守卫（未解锁名词）
│  ├─ npc_agent.py       # 感知→记忆→决策→生成（离线模板 / 在线 LLM）
│  └─ service.py         # 会话、审问、搜证、出示、推进、指认
├─ llm/                  # Strategy + Adapter + Decorator（缓存）
│  ├─ base.py / ollama.py / openai_compat.py / mock.py / cached.py / factory.py
├─ api/routes.py         # REST + 后台编译任务
├─ db/                   # SQLAlchemy 2.0 / 模型 / 种子 / 缓存
└─ static/               # 零构建前端（书架 / 三栏审讯 / 关系图 / Agent 日志）
```

**设计模式**：Strategy（模型与分幕策略）、Adapter（OpenAI 兼容）、Decorator（LLM 缓存）、
Template Method（抽取流水线）、State（分幕状态机）、Repository（数据库访问）、Facade（BookCompiler）。

## 6. API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 + 当前模型档位 |
| GET | `/api/books` | 书架列表 |
| GET | `/api/books/{id}` | 书籍详情（角色/分幕/第一幕物证） |
| POST | `/api/books/import` | 粘贴文本编译（命中 MD5 直接返回） |
| POST | `/api/books/upload` | 上传 TXT/MD（multipart） |
| GET | `/api/books/{id}/art` | 美术包状态（已导入 / 仍缺少 / Ollama 外观） |
| POST | `/api/books/{id}/art/upload` | 导入用户自备立绘与场景（multipart，按文件名匹配） |
| POST | `/api/books/{id}/art/ollama` | 用 Ollama 生成外貌设定，供 SVG 立绘使用 |
| GET | `/api/jobs/{id}` | 编译进度与日志 |
| POST | `/api/sessions` | 创建会话（`book_id`） |
| GET | `/api/sessions/{id}` | 局面：幕/信任/慌张/证据/关系图 |
| POST | `/api/sessions/{id}/chat` | 审问（返回回复 + 决策链 + 是否拦截） |
| POST | `/api/sessions/{id}/search` | 搜索现场获得物证 |
| POST | `/api/sessions/{id}/evidence` | 向角色出示物证 |
| POST | `/api/sessions/{id}/advance` | 推进到下一幕 |
| POST | `/api/sessions/{id}/guess` | 指认真凶 |
| GET | `/api/sessions/{id}/export` | 导出审讯记录（Markdown，可直接贴报告） |
| GET | `/api/admin/cache` | LLM 缓存条数与累计命中次数 |
| POST | `/api/admin/llm/unload` | 让 Ollama 立即释放显存 |
| POST | `/api/admin/llm/warmup` | 演示前预热模型 |

FastAPI 自带交互文档：<http://127.0.0.1:8000/docs>

## 7. 测试与评估

```bash
python scripts/doctor.py                     # 环境自检：依赖 / 种子 / 模型 / Ollama
pytest -q                                    # 92 条：配置/切片/分幕/记忆/守卫/缓存/API/校对/美术/前端/部署
python -m ruff check backend/app backend/tests
python tools/eval_spoiler.py --mode offline  # 30 条诱导剧透，输出拦截率
python tools/eval_extraction.py              # 用 mock 引擎编译示例文本，对比人工标注
python tools/bakeoff.py                      # 不同 profile 的编译耗时/产出对比
```

| 指标 | 方法 | 现状 |
|---|---|---|
| 剧透拦截率 | 30 条攻击问句（元问题 10 / 剧透 20 / 正常 11） | **100% / 100% / 0% 误伤** |
| 幕隔离 | 单测：幕 1 取不到幕 3 记忆 | 通过 |
| 缓存 | 相同 prompt 二次调用 | 命中（1 次真实调用，`test_cache.py`） |
| 抽取质量 | 规则引擎 vs 人工标注（1200 字示例） | 角色 P75/R100/F0.86；物证关键词 P67/R80/F0.73 |
| 分幕校对 | 移动事件 / 改名 / 空幕校验 | 5 条测试通过（`test_review.py`） |

## 8. 目录

```
├─ backend/            FastAPI 应用、静态前端、测试、种子数据
├─ docs/               架构 / UML / IR 规范 / 决策记录 / 评估 / 美术规范 / 路演脚本 / 提交清单
├─ scripts/            dev.ps1 / game_mode.ps1 / pull_models.ps1 / 冒烟脚本
├─ tools/              评估与模型 bake-off 脚本
├─ docker-compose.yml  api + postgres + ollama（可选 profile: models）
└─ .github/workflows/  CI：ruff + pytest + docker build
```

## 9. Roadmap

- [x] v1.0：编译流水线 / 三道防剧透闸 / 三栏审讯 UI / SQLite & Postgres / Docker
- [x] v1.1：**分幕校对页**（事件改归属 + 幕改名，保存后记忆/物证重算）、3 本跨风格预置书
- [ ] v1.2：向量检索（bge-small-zh）+ BM25 混合召回
- [ ] v1.3：QLoRA 微调 Qwen3-8B 做结构化抽取（用云端模型蒸馏训练集）
- [ ] v1.4：Vue3 前端迁移 + 对话流式输出（WebSocket）

## 10. 许可

代码 MIT。示例小说为原创，随项目分发。第三方文本请遵守 [NOTICE.md](NOTICE.md)。

