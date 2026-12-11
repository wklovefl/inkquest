# 发布到 GitHub（照着做即可）

本地仓库已经初始化并提交，工作区干净。只差一个远端。

## 1. 创建仓库并推送

在 GitHub 上新建一个 **Public** 仓库（不要勾选 README / .gitignore / license），然后：

```powershell
cd d:\project\softwareProject
git branch -M main
git remote add origin https://github.com/<你的用户名>/inkquest.git
git push -u origin main
```

## 2. 打 tag 并发布 v1.1.0

```powershell
git tag -a v1.1.0 -m "InkQuest v1.1.0: act review + 3 cross-style seed worlds"
git push origin v1.1.0
```

在 GitHub → Releases → Draft a new release，选择 `v1.1.0`，标题写 `v1.1.0`，正文可直接复制：

```markdown
## 亮点
- 分幕校对页：AI 自动分幕 + 人工校正（事件改归属、幕改名，记忆/物证同步重算）
- 三本跨风格预置世界：封闭圆 / 多叙述者 / 单元剧
- 三道防剧透闸门：幕锁（物理隔离）+ 信任门 + 证据门；输入/输出双守卫
- 模型四档：mock / dev(qwen3:4b) / demo(qwen3:8b) / api(OpenAI 兼容)
- 39 条 pytest、ruff、CI、Docker Compose

## 快速开始
```bash
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# http://127.0.0.1:8000
```

## 数据与合规
仓库不含任何第三方版权文本；示例小说为原创。私人文本请放 `backend/data/private/`（已忽略）。
```

## 3. 替换 README 徽章里的仓库地址

把 README 顶部 CI 徽章换成：

```markdown
[![CI](https://github.com/<你的用户名>/inkquest/actions/workflows/ci.yml/badge.svg)](https://github.com/<你的用户名>/inkquest/actions/workflows/ci.yml)
```

## 4. 截图 / GIF（建议 4 张）

1. 书架（三本书 + 导入框）
2. 三栏审讯 + 右栏 Agent 日志（含红色守卫拦截）
3. 出示物证后 NPC 松口（慌张 25）
4. 分幕校对页

放到 `docs/assets/`，在 README 里用 `![截图](docs/assets/shelf.png)` 引用。
（`docs/assets` 已在 `.dockerignore` 中，不影响镜像。）

## 5. 发布前自检

```powershell
git status --short          # 必须为空
git log --oneline           # 检查提交信息
python -m pytest -q         # 39 passed
python tools/eval_spoiler.py
```

确认没有把 `.env`、`*.db`、`backend/data/private/` 推上去：

```powershell
git ls-files | Select-String -Pattern '\.env$|\.db$|data/private'
```
