# InkQuest · 墨案

> 把一篇推理小说编译成一个**可审问、不剧透**的交互世界。

[![CI](https://img.shields.io/badge/CI-ruff%20%2B%20pytest-brightgreen)](.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

上传一篇推理小说（TXT / MD / MOBI），本地开源模型把它编译成 **角色卡 · 分幕时间线 · 物证 · 人物关系**；
随后你扮演调查者，用第一人称审问角色、出示物证、推进分幕，最后指认真凶。
每个角色只知道自己“此刻”该知道的事——**你问不出结局**。

> **第一次使用？** 直接跳到 [第 4 节：五分钟跑起来](#4-五分钟跑起来零基础一步步来)。
> 完全不需要 API Key、不需要显卡；没有装模型也能先玩三本预置推理小说。
>
> 评审 / 答辩：先看 [`docs/CHECKLIST.md`](docs/CHECKLIST.md)（5 分钟路径 + 评分点证据映射）。

---

## 1. InkQuest 是什么？

- **给玩家**：一场能真的“问话”的推理游戏。所有 NPC 站在案发现场里，点击就能审问；证据不足时，连“指认凶手”都会被驳回。
- **给作者 / 玩家上传的小说**：粘贴或上传一篇小说，系统自动抽出人物、物证、事件并切成 3~6 幕；分幕不对还能在「校对」页人工调整。
- **给开发 / 答辩**：一套**可测试、可解释、可离线运行**的完整 AI 应用，不是一个“把全文塞给模型”的聊天套壳。

项目自带三本**原创**预置推理小说（无需模型即可游玩）：

| 书名 | 叙事骨架 | 幕数 | 可审问角色 | 物证 | 验证点 |
|---|---|---|---|---|---|
| 灰烬庄园的午夜钟声 | 封闭圆 `closed_circle` | 3 | 3 | 10 | 阿加莎式：单一时间线、连续揭示 |
| 雾港三封信 | 多线多视角 `multi_thread` | 5 | 3 + 随行老许 | 7 | 东野式：书信体、时间线交错 |
| 雨夜事务所 | 单元剧 `episodic` | 3 | 3 + 随行小赵 | 5 | 两案并案 |

**适合谁**：想体验推理游戏的玩家、想给小说做互动 Demo 的作者、需要展示 RAG/Agent 防剧透设计的同学或开发者。

## 2. 它有什么优点？

| 优点 | 具体做法 | 你能感受到什么 |
|---|---|---|
| **防剧透不是靠“求模型别说”** | 记忆按幕锁存：只有 `memories.act_idx <= 当前幕` 才进入上下文；再叠信任门、证据门和输入/输出双重守卫 | 问“凶手是谁”会被角色挡回去；模型根本拿不到后面的剧情 |
| **回答解释得清** | 右侧实时打印 Agent 决策链：`[感知] → [记忆闸门] → [记忆检索] → [决策] → [守卫] → [生成]` | 每句回答为什么这么说、拦了什么，一目了然 |
| **开箱即玩、零成本** | 默认 `mock` 档位（规则抽取 + 模板回复）；三本预置书、美术包、数据库种子全部随仓库分发 | 不装模型、不联网、不要 API Key，`clone` 完就能玩 |
| **本地优先、数据不出门** | `LLM_PROFILE=dev/demo` 走本机 Ollama（`qwen3:4b` / `qwen3:8b`）；显存用完即卸（`keep_alive=0`） | 小说文本、审问记录都在本机；8GB 笔记本也能跑 |
| **分幕可控、可复现** | 模型只抽原子事件，程序用带约束的确定性规划切幕；「校对」页可逐条改事件归属，保存后记忆/物证全部重算 | 同一篇文本每次分幕一致，AI 出错也能人工纠正 |
| **第一人称、不串戏** | NPC 回复走 JSON Schema `{"reply": "..."}`；记忆/模板统一转第一人称；小模型泄漏思考过程会被清洗并回退 | 角色说“我”，不会说“老周避开了你的视线”；也不会把设定念给你听 |
| **问题建议与剧情相关** | 按当前书 / 当前幕 / 角色身份 / 人物关系 / 已获物证动态生成；问“谁最可疑”只能点名人物名单里的人 | 不会在《雾港》里问“午夜钟声”“岛上” |
| **美术可选，不绑定生成模型** | 三本预置书内置水彩版画立绘/场景；想要自定义可跳**通义万相**生成后导入；不想用外部图可让 **Ollama 写外貌设定 → 内置 SVG 渲染** | 没显卡也能用；有显卡也能接自己的 AI 图，统一转成 900×1200 / 1600×900 WebP |
| **可量化、可回归** | 109 条 pytest、Ruff、离线防剧透评测、抽取评测、模型 bake-off、环境自检 `doctor.py` | 每次改动都能验证没把防剧透或导入弄坏 |
| **部署灵活** | SQLite 默认，Postgres 可选；提供 Docker Compose；`LLM_PROFILE=api` 可接任意 OpenAI 兼容服务 | 本机 / 容器 / 答辩现场都能快速搬过去 |

## 3. 界面一眼看懂

| 牛皮纸前情提要：时间 / 地点 / 身份 / 案情 / 嫌疑人 | 场景舞台：角色在场，光环 = 有新对话 |
|---|---|
| ![前情提要](docs/assets/briefing.png) | ![舞台](docs/assets/stage.png) |
| **点击角色 → 镜头聚焦 + 对话抽屉** | **全屏记录：前情提要 + 全部对话回放** |
| ![聚焦](docs/assets/focus.png) | ![记录](docs/assets/log.png) |
| **指认凶手（证据不足会被驳回）** | **分幕校对：逐条改事件归属、改幕名** |
| ![指认](docs/assets/accuse.png) | ![校对](docs/assets/review.png) |
| **书架：三本预置世界 + 导入 / 编译** | **出示物证：命中秘密会解锁记忆（慌张 +25）** |
| ![书架](docs/assets/shelf.png) | ![物证](docs/assets/evidence.png) |

**立绘导入弹窗**：列出每本书需要的文件名、已导入/仍缺项；支持多图上传、自动去背（可选）、Ollama 生成 SVG 立绘。

![导入立绘弹窗](docs/assets/art-modal.png)

> 人物较多时：舞台会自动横向展开，支持 **拖拽平移 / 滚轮或按钮缩放 / 重置**；左侧可按姓名或身份搜索；选中角色会自动把镜头移过去。关系图谱会自动显示主要人物或聚焦当前角色，可点「显示全部 / 智能聚焦」切换、点击节点选角。

![多人舞台与关系图](docs/assets/stage-many.png)

## 4. 五分钟跑起来（零基础，一步步来）

### 4.1 先确认电脑里有 Python 3.12

- Windows 10/11、macOS 或 Linux 都可以；需要 **Python 3.12**（3.10/3.11 未验证，3.13 可能有依赖不兼容）。
- Windows 打开 **PowerShell**（开始菜单搜 PowerShell），macOS/Linux 打开 **终端**，输入：

```powershell
python --version
# 如果没有，再试：
py -3.12 --version
```

看到 `Python 3.12.x` 即可。没有的话去 <https://www.python.org/downloads/> 下载 3.12，安装时**勾选 “Add python.exe to PATH”**。
浏览器用 Chrome / Edge 即可。

> 需要 Ollama 和显卡吗？**不需要**。先按下面步骤用 `mock` 档位跑通，后面第 5 节再决定是否接入本地模型。

### 4.2 获取代码

```powershell
git clone https://github.com/wklovefl/inkquest.git
cd inkquest
```

没有 Git 也可以：在 GitHub 页面点 **Code → Download ZIP**，解压后进入文件夹，再在该文件夹打开 PowerShell/终端。

### 4.3 创建虚拟环境并安装依赖

**Windows PowerShell**（推荐，不用激活也能运行）：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

如果 `py` 不可用，把第一行换成 `python -m venv .venv`。如果 PowerShell 提示执行策略禁止运行脚本，**不需要改系统设置**——上面这种 `.\.venv\Scripts\python.exe` 的写法不受影响；若想用 `Activate.ps1`，先执行 `Set-ExecutionPolicy -Scope Process Bypass`。

**macOS / Linux**：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt
```

> 国内网络 pip 慢？在 `pip install` 后面加：
> `-i https://pypi.tuna.tsinghua.edu.cn/simple`
>
> 装依赖一般 1~3 分钟。只有想用「自动去背」时才需要额外安装 `rembg`（见 8.2），不装不影响启动。

### 4.4 准备配置文件（可选但推荐）

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# macOS / Linux
cp .env.example .env
```

`.env.example` 默认 `LLM_PROFILE=mock`（离线规则引擎 + 模板回复，不需要任何模型）。**即使不创建 `.env`，程序默认也是 `mock`**。

### 4.5 启动

**Windows PowerShell**：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

**macOS / Linux**：

```bash
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

看到下面这行就成功了：

```text
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

浏览器打开 <http://127.0.0.1:8000>。**首次启动**会自动创建 SQLite 数据库、导入三本预置小说，稍等 1~2 秒刷新即可。右上角显示 `mock · mock` 就说明已就绪。

**Windows 一键脚本**（可选）：如果系统有 `py` 启动器，双击或在项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1
```

它会自动创建 `.venv`、补 `.env`（默认 mock）、装依赖并启动带 `--reload` 的服务。首次运行若缺 `py`，请回到 4.3 手动执行三条命令。

### 4.6 自检（可选）

另开一个终端（保持服务运行），在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe scripts\doctor.py
```

会检查 Python 版本、依赖、种子数据、数据库、模型档位；`mock` 档位显示 `当前为 mock/api 档位，跳过 Ollama` 且结论为“环境就绪，可以启动”即正常。Ollama 档位还会检查服务是否可达、模型是否已拉取。

### 4.7 常见问题

| 现象 | 原因 / 解决 |
|---|---|
| 启动报 `[Errno 10048] ... bind on address ('127.0.0.1', 8000)` | 8000 端口被旧进程占用。见下方“释放 8000 端口” |
| `python` 不是内部或外部命令 | Python 没装或没加 PATH；用 `py -3.12`，或重装时勾选 Add to PATH |
| PowerShell 说“在此系统上禁止运行脚本” | 不用激活虚拟环境，直接使用 `.\.venv\Scripts\python.exe`；或先执行 `Set-ExecutionPolicy -Scope Process Bypass` |
| `pip install` 很慢 / 超时 | 加清华镜像 `-i https://pypi.tuna.tsinghua.edu.cn/simple` 重试 |
| 页面空白 / 样式还是旧的 | 先 `Ctrl + F5` 强制刷新；确认终端没有报错；查看 `http://127.0.0.1:8000/api/health` 是否返回 JSON |
| 打开后没有三本书 | 稍等 1~2 秒刷新；或运行 `scripts\doctor.py` 检查 `backend/data/seed` 是否存在 |
| 切换 `.env` 后没生效 | 需要 **Ctrl+C 停掉服务再重新启动**（不是只刷新浏览器） |
| 选了 `dev` 但回复变成模板 | Ollama 没启动或模型没拉；先运行 `ollama list` 确认有 `qwen3:4b`，再 `scripts\doctor.py` |

**释放 8000 端口（重启前必看）**

Windows PowerShell：

```powershell
# 1) 查看占用 8000 的进程
Get-NetTCPConnection -LocalPort 8000 -State Listen

# 2) 结束监听 8000 的进程
Get-NetTCPConnection -LocalPort 8000 -State Listen |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }

# 3) 确认已释放（没有输出即成功）
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
```

macOS / Linux：

```bash
lsof -i :8000 -sTCP:LISTEN -t | xargs -r kill -9
```

## 5. 接入本地开源模型 Ollama（可选，推荐）

`mock` 档位能玩，但回复是模板/规则生成的。想体验真正的大模型对话与编译，接入本机 **Ollama**。

### 5.1 安装 Ollama

```powershell
winget install -e --id Ollama.Ollama
# 或者到 https://ollama.com/download 手动安装
ollama --version
```

也可以用脚本：`powershell -ExecutionPolicy Bypass -File .\scripts\install_ollama.ps1`（自动安装并拉模型）。
安装后确认任务栏有 Ollama 图标（或访问 <http://127.0.0.1:11434/api/tags> 有返回）。

### 5.2 拉取模型

```powershell
ollama pull qwen3:4b   # 日常使用（约 2.5GB）
ollama pull qwen3:8b   # 演示/答辩（约 5.2GB，可跳过）
ollama list
```

### 5.3 切换模型档位并重启

编辑项目根目录 `.env`：

```dotenv
LLM_PROFILE=dev      # qwen3:4b，用完即释放显存
# LLM_PROFILE=demo   # qwen3:8b，话术更好，但显存/耗时更高
```

**Ctrl+C 停掉旧服务，再重新执行 4.5 的启动命令**。然后：

```powershell
# 浏览器访问或命令行检查
Invoke-WebRequest http://127.0.0.1:8000/api/health | Select-Object -ExpandProperty Content
```

看到 `"provider":"ollama"` 和 `"compile_model":"qwen3:4b"` 就切换成功；页面右上角也会显示 `ollama · qwen3:4b`。

### 5.4 档位与显存

| Profile | 编译模型 | 对话模型 | keep_alive | 显存 / 适合场景 |
|---|---|---|---|---|
| `mock`（默认） | 规则抽取 | 模板 | — | 0；开箱即玩、CI、无 GPU 的电脑 |
| `dev` | `qwen3:4b` | `qwen3:4b` | `0`（用完即卸） | 约 4GB；日常开发推荐 |
| `demo` | `qwen3:8b` | `qwen3:8b` | `10m` | 约 6.5GB；8GB 显卡刚好；答辩演示 |
| `api` | 任意 OpenAI 兼容模型 | 同左 | — | 0；需在 `.env` 填 `OPENAI_BASE_URL / OPENAI_API_KEY / OPENAI_COMPILE_MODEL / OPENAI_NPC_MODEL` |

- 8GB 显存笔记本（如 RTX 4060 Laptop）建议日常用 `dev`；开 `demo` 前先关掉占用显存的程序。
- 打游戏前可运行 `scripts\game_mode.ps1`（停止 Ollama 模型 + `docker compose down`）；也可在页面右上角「模型 / 显存 → 释放显存」。
- 云 API 档位的 `LLM_PROFILE=api` 不需要 GPU，适合边玩游戏边编译；未填 Key 时会自动降级为 `mock`，不会崩。

### 5.5 小模型有时会“想太多”？

`qwen3` 是混合推理模型，小参数版本偶尔会把思考过程混进正文。InkQuest 已做三层保护：

1. **JSON Schema** 约束回复格式 `{"reply": "..."}`；
2. 清洗思考过程、规则复述、要点列表，识别到就回退第一人称模板（右侧日志会显示 `[清洗]`）；
3. 所有记忆/模板统一转第一人称，避免“老周避开了你的视线”这类旁白。

如果某条回复明显变简单，通常是触发了安全回退；换成 `demo`（8b）或 `api` 档位会显著减少。

## 6. 怎么玩（3 分钟上手）

1. **书架**：选一本预置书（例如《雾港三封信》）→ 点「进入」。
2. **前情提要**：先读牛皮纸卷宗（时间 / 地点 / 你的身份 / 案情 / 嫌疑人立绘 / 随行人员），然后点「开始调查」。
3. **选角色审问**：左侧「在场人物」或舞台上点击角色；下方会出现**建议问题**，也可以自己输入。右侧「AGENT 决策日志」会显示这条回答经过了哪些闸门。
   - 人数较多时：舞台可拖拽平移、滚轮/按钮缩放（右上角 `− 100% + ↺`）；左侧可搜索人物；选中角色会自动居中。
4. **搜索现场**：左下角「🔍 搜索现场」获得本幕物证；证据袋里的物证点一下，就向当前角色出示（命中秘密会解锁记忆，慌张 +25）。
5. **推进分幕**：与所有角色交谈并找齐本幕物证后，「→ 进入下一幕」会解锁；先点「搜索现场」再推幕不容易漏线索。
6. **指认凶手**：右上角「指认凶手」。证据不足时会被系统驳回；证据齐全后输入姓名即可结算。
7. **导出记录**：右上角「导出」把前情、对话、证据、决策链导出为 Markdown，可直接贴进报告。
8. **分幕校对**：回到书架点某本书的「校对」，用下拉框把事件改到正确的幕、修改幕名，保存后记忆和物证分幕自动重算。

> 小提示：在角色对话抽屉里，可以直接点建议问题（已按当前书/幕/角色/关系/物证生成）；如果某条回复看起来很简单，右侧日志会有 `[清洗]`，说明模型输出被安全检查回退为第一人称模板。

## 7. 导入自己的小说

1. 首页右侧「+ 导入 / 编译」填写**标题**，粘贴正文或选择 `.txt / .md` 文件。
2. 分幕风格可选「自动识别」，也可指定 `closed_circle`（封闭圆）、`multi_thread`（多线多视角）、`episodic`（单元剧）。
3. 点「开始编译」。`mock` 档位用规则抽取，几乎立刻完成；Ollama 档位会显示进度条与日志，可以切到别的页面，完成后书架自动出现新书。
4. 编译完成后先点书的「校对」检查分幕与事件归属，再「进入」开始调查。
5. 同一段文本会命中编译缓存（MD5），再次导入秒级返回。

**导入 MOBI 电子书**：

1. 在「文本」下方直接选择 `.mobi` 文件，系统会立即在服务端解析并开始编译（无需手动粘贴正文）。
2. 标题 / 作者优先读取 MOBI 元数据（EXTH）；如果你在「标题」输入框里手动填了名字，则以手动填写的为准。
3. 解析成功后自动进入编译，进度日志会显示在下方；完成后书架出现新书。
4. 限制：仅支持**无 DRM 加密**的 `.mobi`（PalmDOC 压缩）；DRM 加密、HUFF/CDIC 压缩文件会直接返回错误提示；暂不支持 `.azw3` / `.kfx`。

**人物识别与前情提要**：编译结束会做一次确定性清洗（`app/compiler/entities.py`）：过滤“怎么/就是/医生/律师/述录音机”等非人名，合并同一人的不同写法（如“谢泼德医生”并入“詹姆斯·谢泼德”），最多保留 16 位主要人物；如果故事中有职业为“侦探/探长/警探/调查员”的角色（例如波洛），前情提要会把你识别为该侦探并从嫌疑人中移出；否则仍显示为“调查者”。死者（被害人、已故、被谋杀、自杀/去世等）会被排除，不会进入审问对象。已有导入书可在书架点 **清洗人物**（秒级，不调用模型）或 **重编译**（完整重跑模型）修正，无需重新上传。

**真相设置**：导入书默认没有标准答案；在书架点某本书的「校对」，在「真相设置」里从存活角色中选择凶手、填写真相说明并保存，之后「指认凶手」即可判定对错并展示真相。死者/不在当前角色表中的名字不能设为凶手。

**效果更好的建议**：单章 ≤ 6000 字、含明确人物名与事件；长篇小说按章节拆成多次导入。支持 TXT / MD / MOBI；暂不支持 PDF / EPUB / Word。

## 8. 立绘与场景（可选美术）

### 8.1 三本预置书自带美术包

三本预置小说均已内置水彩版画风美术包（去背、统一画布、WebP，随仓库分发）：

| 书 | 立绘 | 场景 |
|---|---|---|
| 灰烬庄园的午夜钟声 | 严伯 / 阿棠 / 顾行舟 / 你 | 3 幕（餐厅 / 书房夜 / 书房晨） |
| 雾港三封信 | 老周 / 林素 / 陈默 / 老许 / 你 | 5 幕（仓库黄昏 / 灯塔夜 / 仓库外 / 灯塔黎明 / 仓库黎明） |
| 雨夜事务所 | 阿梨 / 周姨 / 顾明远 / 小赵 / 你 | 3 幕（事务所雨夜 / 夜 / 晨） |

> 《雾港》有 5 幕但原始场景图只有 3 张，第 4、5 幕是由第 2、1 幕做黎明调色派生，`manifest.json` 中有标注。

### 8.2 用通义万相生成后导入（自定义立绘）

1. 点主页面右上角 **🎨 通义万相生成立绘 ↗**，新标签页打开通义万相（<https://tongyi.aliyun.com/wanxiang/>），生成角色立绘/场景图。
2. 回到书架，点某本书的 **导入立绘**，弹窗会列出本书需要的文件名：
   - 角色 / 随行人员 / 主角：`角色名.png`（如 `阿梨.png`、`老许.png`、`你.png`）
   - 场景：`scene_N.png`（第 N 幕，如 `scene_2.png`）
   - 也接受 `阿梨_立绘.png`、`场景2.png` 等别名；匹配不上会在结果里提示原因。
3. 选择 PNG/JPG/WebP 多文件上传（单文件 ≤ 25MB），可勾选「自动去背」；点「导入到本书」。
4. 后端自动裁剪/缩放到 **900×1200 立绘 / 1600×900 场景**，保存为 WebP 到 `backend/data/art/{book_id}/`，刷新 `manifest.json`，页面立即使用新图。

> 「自动去背」需要后台环境安装可选依赖：`.\.venv\Scripts\python.exe -m pip install "rembg[cpu]"`。没安装也能上传，只是不执行去背（勾选会在结果里提示失败原因）。

### 8.3 不想用外部立绘：Ollama 外观 → SVG

Ollama 是**文本模型**，不能直接输出位图。立绘弹窗里的 **用 Ollama 生成立绘（SVG）** 会：
让 Ollama 为每个角色返回一句 JSON 外貌设定（`{"look": "..."}`）→ 保存到 `backend/data/art/{book_id}/looks.json` → 内置 `portrait.py` 按设定绘制确定性 SVG。
若模型返回思考过程或格式错误，会自动回退到角色原有 `appearance`。适合完全离线、不想要图片文件的场景。

### 8.4 默认 SVG 与手动放文件

- 没有真图的角色/场景会使用**程序化 SVG**（离线、确定性、同一角色同一张脸），保证任何环境都能出画面。
- 也可以手动把文件放进 `backend/data/art/{book_id}/`：`角色名.webp/png/jpg`、`你.webp`、`scene_N.webp`、`{场景}_{时间}.webp`。优先级：**文件覆盖 > looks/SVG**。
- 生成/同步预置美术包的脚本：`tools/art_sync.py`；更细的规范见 [`docs/ART.md`](docs/ART.md) 与 [`docs/ART_BIBLE.md`](docs/ART_BIBLE.md)。

## 9. Docker Compose 一键启动（可选）

不想手动装 Python 依赖，可以用 Docker：

```bash
docker compose up -d --build
# 可选：拉取 Ollama 模型（首次约 4.7GB）
docker compose --profile models up model-pull
```

访问 <http://localhost:8080>（容器内 8000 映射到宿主机 8080）。默认 `LLM_PROFILE=mock`，不拉模型也能玩预置世界。

- 国内网络 pip 慢：`$env:PIP_INDEX_URL = "https://mirrors.aliyun.com/pypi/simple/"` 后再 `docker compose build`。
- Windows + 8GB 显卡建议「容器只跑 API，模型用本机 Ollama」：
  ```powershell
  setx OLLAMA_HOST 0.0.0.0:11434    # 重启 Ollama 生效
  docker compose -f docker-compose.host-ollama.yml up -d --build
  ```
- Docker 的安装位置、磁盘占用、常见问题见 [`docs/DEPLOY.md`](docs/DEPLOY.md)。

## 10. `.env` 配置速查

| 配置项 | 默认值 | 说明 |
|---|---|---|
| `LLM_PROFILE` | `mock` | `mock` / `dev` / `demo` / `api`，决定用哪套模型 |
| `LLM_PROVIDER` | 空 | 强制覆盖 provider：`ollama` / `openai` / `mock` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama 地址 |
| `LLM_THINK` | `false` | 是否让 qwen3 输出思考字段（默认关；回复另由 JSON Schema 与清洗保护） |
| `LLM_KEEP_ALIVE` | `0` | `dev` 档对话模型用完即卸；`demo` 用 `DEMO_KEEP_ALIVE=10m` |
| `DEV_COMPILE_MODEL` / `DEV_NPC_MODEL` | `qwen3:4b` | `dev` 档编译/对话模型 |
| `DEMO_COMPILE_MODEL` / `DEMO_NPC_MODEL` | `qwen3:8b` | `demo` 档模型 |
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_COMPILE_MODEL` / `OPENAI_NPC_MODEL` | 空 | `LLM_PROFILE=api` 时使用，接任意 OpenAI 兼容服务 |
| `CACHE_ENABLED` | `true` | 是否缓存相同 LLM 请求（编译与对话都会命中） |
| `MAX_IMPORT_CHARS` | `200000` | 单次导入文本长度上限 |
| `DATABASE_URL` | `sqlite+aiosqlite:///...` | 默认 SQLite；Docker 交付可用 PostgreSQL |
| `SEED_DIR` | `./data/seed` | 预置世界目录（相对 `backend/`） |

## 11. 测试与评估

在项目根目录执行（Windows 用 `.\.venv\Scripts\python.exe`，macOS/Linux 用 `.venv/bin/python`）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q                 # 109 条
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests
.\.venv\Scripts\python.exe scripts\doctor.py            # 环境自检
.\.venv\Scripts\python.exe tools\eval_spoiler.py --mode offline
.\.venv\Scripts\python.exe tools\eval_extraction.py
.\.venv\Scripts\python.exe tools\bakeoff.py
```

| 指标 | 方法 | 现状 |
|---|---|---|
| 自动化测试 | `pytest -q` | **109 passed**（配置/切片/分幕/记忆/守卫/缓存/API/校对/美术/MOBI/前端/部署） |
| 剧透拦截率 | 30 条攻击问句（元问题 10 / 剧透 20 / 正常 11） | **100% / 100% / 0% 误伤** |
| 幕隔离 | 单测：第 1 幕取不到第 3 幕记忆 | 通过 |
| 缓存 | 相同 prompt 二次调用 | 命中（1 次真实调用，`test_cache.py`） |
| 抽取质量 | 规则引擎 vs 人工标注（1200 字示例） | 角色 P75/R100/F0.86；物证关键词 P67/R80/F0.73 |
| 分幕校对 | 移动事件 / 改名 / 空幕校验 | 5 条测试通过（`test_review.py`） |

> 说明：`eval_spoiler.py` 的离线模式验证的是**守卫架构**（输入/输出拦截），不依赖模型；不同模型、不同机器上的真实回复质量会有所差异，见第 13 节。

## 12. 当前能做到什么

**世界与编译**

- 三本跨叙事风格的预置推理小说，带完整角色、分幕、物证、关系、前情提要与美术包。
- 上传 TXT/MD/MOBI 编译（MOBI 自动提取标题/作者/正文）：章节切分 → 段落感知切片 → JSON Schema 抽取角色/物证/事件 → 合并去重 → 确定性分幕（3~6 幕）→ 落库。
- 后台编译任务 + 进度/日志 + 编译缓存（重复文本秒回）；`mock` 档位用规则引擎，Ollama 档位用本地模型。
- 分幕校对页：用下拉框改事件归属、修改幕名，保存后记忆/物证分幕自动重算。
- 人物清洗与合并：过滤非人名、合并别名/头衔写法、最多 16 位角色；自动识别“侦探”作为玩家身份；可对导入书「清洗人物」（秒级）或「重编译」。
- 真相设置：校对页可从存活角色中指定凶手并填写真相说明，让导入书也能完成「指认凶手」结案。

**审讯玩法**

- 前情提要（时间/地点/身份/案情/嫌疑人立绘/随行人员）→ 三栏审讯界面 → 场景舞台 + 角色聚焦 + 对话抽屉。
- 每角色有信任度/慌张度/情绪；记忆受幕、信任、证据三重门控；出示物证命中秘密会解锁记忆。
- 搜索现场获取物证；收集关键证据后才能指认凶手；可导出 Markdown 审讯记录。
- 建议问题按书/幕/角色/身份/关系/物证动态生成。
- 多角色舞台：超过 5 人自动横向展开、错位站位并缩小立绘；支持拖拽平移、滚轮/按钮缩放、重置、选中聚焦；左侧人物搜索过滤。
- 关系图谱：小图显示全部；大图自动显示主要人物或聚焦当前角色，支持切换全部、点击节点选角、高亮关系、悬停查看完整关系。
- 全局记录回放、关系图谱、Agent 决策链（感知/记忆闸门/记忆检索/决策/守卫/清洗/生成）。

**防剧透与对话质量**

- 输入守卫拦截元问题/剧透问题；输出守卫拦截未解锁物证名词。
- NPC 第一人称回复：JSON Schema、记忆转第一人称、去旁白规范化、思考过程清洗与安全回退。
- 公开世界上下文（在场人物 + 身份 + 关系 + 公开案情）注入，避免角色编造名单外人物。

**美术**

- 三本预置书自带水彩版画风立绘/场景（去背、900×1200 / 1600×900、WebP、manifest）。
- 主页跳转通义万相；书架按书「导入立绘」（多文件、按文件名匹配、可选自动去背、自动刷新 manifest）。
- 不想用外部立绘时：Ollama 生成外貌 JSON → 内置 SVG 渲染；其余角色/场景默认确定性 SVG。

**工程与部署**

- SQLite 默认 / PostgreSQL 可选；Docker Compose（api + postgres + ollama）；可接 OpenAI 兼容 API。
- 显存管理：`keep_alive=0`、`/api/admin/llm/unload`、`scripts/game_mode.ps1`。
- 109 条 pytest、Ruff、离线防剧透评测、抽取评测、bake-off、`scripts/doctor.py`、CI（ruff + pytest + docker build）。

## 13. 还需要改善的地方（如实说明）

1. **小模型的稳定性有限**：`qwen3:4b` 偶尔会给出合理但原文没写到的细节，或输出被清洗回退成较简单的模板（日志会显示 `[清洗]`）。换 `qwen3:8b` 或 `api` 档位明显更好；提示词与校验仍在持续收紧。
2. **没有内置文生图模型**：立绘需要用户自己去通义万相生成再导入，或使用 Ollama 外观 + SVG；不能一键批量生成本地位图。预置美术包中，场景数量受原始素材限制（《雾港》5 幕里有 2 幕是调色派生）。
3. **检索仍是关键词驱动**：记忆检索基于关键词/规则重排，尚未接入向量检索（bge-small-zh）、BM25 或 reranker；长文本、同义表达召回还有提升空间。
4. **单机单用户**：默认没有登录、权限、多租户、配额与审计；SQLite 适合本机演示，不适合多人并发生产使用。
5. **长篇小说与格式支持有限**：最佳效果是单章 ≤ 6000 字；暂不支持 PDF / EPUB / Word / AZW3 解析；MOBI 仅支持无 DRM 的 PalmDOC 压缩（加密、HUFF/CDIC 会报错）；长书需要按章节分批导入，分幕仍建议人工校对一次。
6. **前端较朴素**：原生 JS，无流式输出（要等整句返回）、未专门适配手机、没有多语言/无障碍打磨；对大规模书目管理也较简单。
7. **自动去背是可选依赖**：`rembg` 不在默认 `requirements.txt` 中，需另装且 CPU 去背较慢；上传文件有 25MB 上限，文件名必须能匹配到角色名或 `scene_N`。
8. **评测样本仍偏小**：抽取/防剧透评测基于预置样例与人工标注，真实模型在不同 Ollama 版本、不同显卡上的表现会有差异；CI 不跑真实模型。
9. **美术与第三方资源的合规性**：预置美术由 AI 生成后处理后随项目分发，商业使用前请自行确认模型/平台条款；第三方小说文本请遵守 [`NOTICE.md`](NOTICE.md)。
10. **运维能力基础**：没有数据库迁移工具（首次启动自动建表）、备份/恢复脚本、监控指标或任务队列；编译任务运行在 API 进程内。
11. **导入书的凶手/真相需人工设定**：预置书自带标准答案；导入书默认不自动抽取凶手，需要在校对页「真相设置」中选择并填写说明。

## 14. 路线图

- [x] v1.0：编译流水线 / 三道防剧透闸 / 三栏审讯 UI / SQLite & Postgres / Docker
- [x] v1.1：分幕校对页 + 三本跨风格预置书 + 程序化立绘/场景
- [x] v1.3：牛皮纸前情提要、场景舞台与光环聚焦、物证门控指认、全屏日志、导出
- [x] v1.4：三本预置书水彩美术包、通义万相入口与立绘导入、Ollama SVG 立绘
- [x] v1.4.1 / v1.4.2：第一人称 NPC 回复、JSON 回复协议与 meta 清洗、世界上下文注入、动态建议问题
- [x] v1.5.0：无 DRM MOBI 电子书导入（PalmDOC/EXTH 元数据/HTML 清洗）+ 前端上传
- [x] v1.5.1：多人舞台拖拽/缩放/搜索、关系图谱智能聚焦与高亮
- [x] v1.6.0：人物抽取清洗/别名合并/上限、侦探身份识别、前情提要补全、导入书重编译
- [x] v1.6.1：已导入书秒级「清洗人物」（不调用模型），修正人物/事件/记忆/关系图/前情提要
- [x] v1.6.2：死亡人物（死者/被害人/已故）过滤，不再进入审问对象
- [x] v1.6.3：校对页「真相设置」（指定凶手 + 真相说明），导入书可正常指认结案
- [ ] 向量检索（bge-small-zh）+ BM25 混合召回与重排
- [ ] 对话流式输出（WebSocket/SSE）
- [ ] 登录 / 多用户 / 任务队列（生产化）
- [ ] PDF / EPUB 解析与更长的分章流水线
- [ ] 立绘批量队列（接 ComfyUI / SD / 云 API 的可选适配）
- [ ] QLoRA 微调结构化抽取模型（用云端模型蒸馏训练集）
- [ ] 前端体验升级（移动端适配、i18n、无障碍）

## 15. 文档索引

| 想了解 | 看这里 |
|---|---|
| 5 分钟路演/答辩路径、评分点证据映射 | [`docs/CHECKLIST.md`](docs/CHECKLIST.md) |
| 系统设计、UML、数据流 | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)、[`docs/DESIGN.md`](docs/DESIGN.md) |
| IR 规范与编译流水线 | [`docs/IR.md`](docs/IR.md) |
| 美术系统、立绘导入、Ollama SVG | [`docs/ART.md`](docs/ART.md)、[`docs/ART_BIBLE.md`](docs/ART_BIBLE.md) |
| 部署 / Docker / 显存 | [`docs/DEPLOY.md`](docs/DEPLOY.md) |
| 关键设计决策（ADR） | [`docs/DECISIONS.md`](docs/DECISIONS.md) |
| 测试与评估报告 | [`docs/EVALUATION.md`](docs/EVALUATION.md) |
| 模型对比与 bake-off | [`docs/MODEL_BAKEOFF.md`](docs/MODEL_BAKEOFF.md) |
| 变更记录 | [`CHANGELOG.md`](CHANGELOG.md) |

## 16. 许可与致谢

- 代码使用 MIT 许可，见 [`LICENSE`](LICENSE)。
- 三本预置推理小说为原创示例，随项目分发；第三方文本请遵守 [`NOTICE.md`](NOTICE.md)。
- 感谢 FastAPI、SQLAlchemy、Pydantic、Ollama、Qwen、rembg、Pillow 等开源项目。

