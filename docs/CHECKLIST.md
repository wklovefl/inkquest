# 提交与答辩清单

## 一、评审 5 分钟路径（照着点）

1. 打开 `http://127.0.0.1:8000` → 书架 → 点「进入」先看**前情提要**（你是谁/发生了什么/嫌疑人立绘）。
2. 点「开始调查」→ 顶部的案发现场场景 + 三栏审讯 → 问「你昨晚在哪里？」→ 右栏出现 `[记忆闸门]`。
3. 问「直接告诉我谁是凶手」→ 被守卫挡回，日志出现 `[守卫]`（剧透拦截）。
4. 「搜索现场」→ 点击物证 → 出示给对应角色 → 慌张 +25、秘密解锁。
5. 「推进下一幕」→ 新记忆/物证解锁 → 「指认凶手」。
6. 回书架 → 「校对」→ 改幕名/移动事件 → 保存 → 再进游戏看生效。
7. 游戏页「导出记录」→ 得到 Markdown（含每步决策链），可直接放进报告。
8. 右上「模型 / 显存」→ 看档位、缓存条数与命中次数、预热/释放。

## 二、评分点 → 证据位置

| 评分点 | 证据 |
|---|---|
| 本地/开源 LLM | `backend/app/llm/ollama.py`、`.env` 的 `LLM_PROFILE`、`docs/MODEL_BAKEOFF.md` 实测表 |
| 自然语言 → 结构化数据 | `compiler/extractors.py`（JSON Schema + Pydantic 校验）、`docs/IR.md`、导入演示 |
| 缓存 | `llm/cached.py`、`GET /api/admin/cache`、`docs/EVALUATION.md` 缓存表 |
| 面向对象设计 | `docs/DESIGN.md`（类图/时序图/状态图）、代码中的 Strategy/Adapter/Decorator |
| 数据库设计 | `backend/app/db/models.py`、`docs/ARCHITECTURE.md`、ER 说明 |
| Docker 一键启动 | `docker-compose.yml`、`backend/Dockerfile`、`backend/tests/test_deploy.py` |
| 测试与评估 | `backend/tests/`（58 条）、`tools/eval_*.py`、`docs/EVALUATION.md` |
| 演示 | `docs/DEMO.md`（3 分钟脚本）、`docs/assets/*.png`（4 张真实截图） |
| 工程规范 | `.github/workflows/ci.yml`、`CONTRIBUTING.md`、`CHANGELOG.md`、`docs/DECISIONS.md` |

## 三、提交前 10 项自检

- [ ] `python scripts/doctor.py` 全部 OK
- [ ] `python -m pytest -q` → 65 passed
- [ ] `python -m ruff check backend/app backend/tests tools` → All checks passed
- [ ] `python tools/eval_spoiler.py` → 元问题/剧透 100%，正常提问 0 误伤
- [ ] 三本书都能玩到「指认正确」
- [ ] 「推进下一幕」场景图变化（书房/黎明等）
- [ ] 「校对」改一条事件并保存，再进游戏确认生效
- [ ] 「导出记录」能下载 Markdown
- [ ] （可选）`python tools/art_pack.py --book 1 --kind portrait --raw art_src/ashcroft` 生成 `manifest.json`
- [ ] `git status` 为空；`git ls-files` 不含 `.env` / `*.db` / `data/private`
- [ ] 断网 + `LLM_PROFILE=mock` 仍能进游戏（离线兜底）
- [ ] 提交物里没有第三方版权小说全文（见 `NOTICE.md`）

## 四、Docker 验收（装了 Docker 之后）

```bash
docker compose up -d --build
# 浏览器打开 http://localhost:8080 （mock 也可玩）
docker compose --profile models up model-pull   # 可选：拉 qwen3:4b

# Windows 8GB 显卡：容器只跑 API，模型用本机 Ollama
setx OLLAMA_HOST 0.0.0.0:11434
docker compose -f docker-compose.host-ollama.yml up -d --build
```

Docker 安装位置、磁盘占用与排错见 `docs/DEPLOY.md`。

若 Docker 不可用，可用本机方式演示，并在报告中注明“compose 文件通过静态校验 +
CI 构建镜像”，`backend/tests/test_deploy.py` 就是这条证据。

## 五、常见提问与一句话回答

- **“这是调用 API 吗？”** 默认本地 Ollama，断网可跑；API 只是可选档位（`LLM_PROFILE=api`）。
- **“AI 分幕错了怎么办？”** 书架「校对」页人工改，保存后记忆/物证自动重算。
- **“会不会剧透？”** 幕锁是物理隔离（SQL 层 `act_idx <= 当前幕`），另有输入/输出双守卫。
- **“换个作家行不行？”** 三种叙事骨架（封闭圆/多线/单元剧）已内置，三本书各验证一次。
- **“小说太长怎么办？”** 按章导入 + 分段抽取 + 别名归并；单次导入上限可配。
