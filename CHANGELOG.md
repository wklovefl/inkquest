# Changelog

## [1.6.3] - 2026-12-16

### Added
- 校对页「真相设置」：可从存活角色中指定凶手并填写真相说明，保存到 `book.killer / book.solution`；`GET /api/books/{id}/acts` 返回 `characters / killer / solution`，`PUT` 校验凶手必须是当前可审问角色（死者或未收录角色会被拒绝）。
- 导入书设置凶手后「指认凶手」可正常判定；没有“必须物证”记忆时不再卡在 `can_accuse=false`。
- 测试：导入书真相设置 → 指认对/错 全链路测试。

### Changed
- 版本 1.6.3；pytest 108 → **109**。

## [1.6.2] - 2026-12-16

### Fixed
- 死者不再进入审问对象：`is_dead_character` 根据角色（已故/死者/被害人/受害者/遇害）与正文死亡描述（`X死于…`、`X被谋杀`、`X的葬礼/尸体`、`X之死` 等）过滤死亡人物；《罗杰疑案》中弗拉尔斯太太、罗杰·艾克罗伊德均被排除。
- 快速清洗再次执行时保留已有具体侦探身份（如“侦探赫尔克里·波洛”），不会被退回泛称。

### Changed
- 版本 1.6.2；pytest 107 → **108**。

## [1.6.1] - 2026-12-16

### Added
- `POST /api/books/{id}/cleanup` 与书架「清洗人物」按钮：对已导入书秒级应用人物清洗/合并/侦探身份修正（不调用 LLM），同步修正人物表、事件 who、记忆、关系图与前情提要；《罗杰疑案》实测 49 → 15 位角色，身份识别为侦探赫尔克里·波洛。

### Changed
- 版本 1.6.1；pytest 106 → **107**。

## [1.6.0] - 2026-12-16

### Added
- 人物抽取清洗（`app/compiler/entities.py`）：过滤代词/普通词/职业称谓/物品/组织/半句话等非人名；合并同一人的头衔与别写法（如“谢泼德医生”并入“詹姆斯·谢泼德”）；最多保留 16 位主要人物。
- 抽取提示词强化：只抽有姓名的真实人物、复用已知人物、别名写入 aliases。
- 前情提要身份识别：若故事里有“侦探/探长/警探/调查员”角色（如《罗杰疑案》的赫尔克里·波洛），玩家自动扮演该侦探并从嫌疑人名单移出；补全时间/地点/首段背景，避免半句截断。
- `POST /api/books/{id}/recompile` 与书架「重编译」按钮：导入的书可用最新规则重算，无需重新上传。
- 测试：`test_entities.py` 4 条、`test_api.py` 重编译 1 条。

### Changed
- 版本 1.6.0；pytest 101 → **106**。

## [1.5.1] - 2026-12-16

### Added
- 多人场景舞台：超过 5 人自动横向展开、错位站位并缩小立绘；支持鼠标拖拽平移、滚轮/按钮缩放、双击或 ↺ 重置、选中角色自动聚焦居中；左侧新增人物搜索框。
- 关系图谱优化：超过 8 人时自动显示主要人物（12/16 上限）或聚焦当前角色的关系网；支持「显示全部 / 智能聚焦」切换、点击节点选角、选中角色高亮关系、边标签与悬停提示。
- 测试：`test_frontend.py` 增加舞台/图谱控件接线检查。

### Changed
- 版本 1.5.1；pytest 100 → **101**。

## [1.5.0] - 2026-12-16

### Added
- 支持无 DRM 的 MOBI 电子书导入：`backend/app/compiler/mobi.py`（纯 Python、无新增依赖）解析 PalmDOC 压缩 1/2、UTF-8/CP1252/GBK、MOBI 标题与 EXTH 作者、HTML 转段落文本；拒绝加密 DRM 与 HUFF/CDIC 并给出明确提示。
- `POST /api/books/upload` 识别 `.mobi`（也按文件头 `BOOKMOBI/TEXtREAd` 识别），标题/作者优先取 MOBI 元数据；前端文件选择支持 `.mobi`，选中即上传解析并编译。
- 测试：`test_mobi.py` 新增 8 条（解析、压缩、尾数据裁剪、HTML 清洗、元数据、DRM/坏文件、上传编译）。

### Fixed
- 测试夹具：`conftest.py` 在 `init_db` 前导入模型，保证测试文件可单独运行（不再依赖其他测试碰巧先加载模型）。

### Changed
- 版本 1.5.0；pytest 92 → **100**。

## [1.4.2] - 2026-12-16

### Fixed
- NPC 答非所问/编造人物（如“白鸥号的船长”）：`npc_system_prompt` 新增公开世界上下文（在场人物+身份、与角色相关的关系、公开背景/案情），并要求“只从人物名单里点名怀疑、不编造没写到的细节”。
- 放宽误杀：`sanitize_reply` 不再要求短句必须含“我/你”，`老许最近总在码头转悠。` 这类正常短答不再被回退。
- 离线/回退模式回答“谁最可疑”时会从人物名单中选一个，身份回退只取角色身份句，避免把性格描述当台词。

### Changed
- 版本 1.4.2；pytest 88 → **92**。

## [1.4.1] - 2026-12-16

### Fixed
- NPC 回复第三人称旁白/自称姓名：统一第一人称模板与 `normalize_reply`（`老周避开了你的视线：“…”` → `“…我在…”`）。
- 小模型把思考过程/规则/人设当正文输出：NPC 回复改用 JSON Schema `{"reply": "..."}`，并强化 `sanitize_reply`（meta 标记、要点列表、长文引号片段一律拦截并回退第一人称模板）。
- 记忆注入前统一转为第一人称；出示证据/守卫挡回/离线模板全部改为第一人称，去掉“岛上”等跨书文案。

### Added
- 建议问题按书/幕/角色/关系/物证生成（`build_suggestions` + `CharacterState.suggestions`），前端不再写死“午夜钟声/岛上”。

### Changed
- 版本 1.4.1；pytest 81 → **88**。

## [1.4.0] - 2026-12-16

### Added
- 三本预置小说换装：`tools/art_sync.py` 从 `data/art/src` 批量导入《灰烬庄园》7 张、《雾港》10 张、《雨夜》8 张（rembg 去背 + WebP + manifest）。
- 主页面新增「通义万相生成立绘」入口；书架每本书新增「导入立绘」弹窗（所需文件名清单、多图上传、可选自动去背）。
- 新接口：`GET /api/books/{id}/art`、`POST /api/books/{id}/art/upload`、`POST /api/books/{id}/art/ollama`。
- `app/art/manage.py`（上传匹配/规范化/刷新 manifest）、`app/art/looks.py`（Ollama 外观设定）。
- 不导入外部立绘时可用 Ollama：返回 JSON 外貌设定驱动确定性 SVG（失败自动回退原 appearance）。

### Changed
- 不内置图像生成模型，改由用户自选：通义万相 / Ollama-SVG / 默认 SVG。
- 真图响应加 `Cache-Control: no-store`，导入后立即生效；覆盖优先级改为 WebP 优先。
- 版本 1.4.0；pytest 77 → **81**。

### Docs
- README / `docs/ART.md` 更新美术包、导入流程、API 与 Ollama 说明。

## [1.3.3] - 2026-12-12

### Fixed
- 随行人员（companion）立绘不读取本地图片：`/api/art/side/...` 现在优先返回 `data/art/{book}/{name}.webp`。

### Added
- 《雾港三封信》内置美术包：老周/林素/陈默/老许 立绘 + 5 幕场景（仓库/灯塔，含时间派生）。
- 《雾港》复用“你”的立绘（同一调查者）。

### Changed
- 版本 1.3.3；pytest 76 → **77**（新增 companion 覆盖用例）。

### Docs
- README 新增「释放 8000 端口」命令（Windows PowerShell / macOS / Linux）。

## [1.3.2] - 2026-12-12

### Added
- 《灰烬庄园的午夜钟声》内置美术包：4 张角色立绘（含“你”）+ 3 张场景（黄昏/午夜/黎明），水彩版画风。
- 玩家立绘支持 `backend/data/art/{book_id}/你.webp` 覆盖（此前只有角色立绘可覆盖）。
- `tools/art_pack.py` 支持场景水印裁边（`--trim-right/--trim-bottom`）。

### Fixed
- 前情提要中透明立绘出现深色方块（改为 `mix-blend-mode: multiply` + 透明底）。

### Changed
- 版本 1.3.2；Pillow 约束放宽为 `>=11.2,<14`（rembg 会升级 Pillow）。

## [1.3.1] - 2026-12-12

### Added
- `docs/ART_BIBLE.md`：统一画风锚点、负面词、12 个角色 + 9 个场景的英文 Prompt、QA 清单、授权说明。
- `tools/art_pack.py` + `app/art/pack.py`：去背（rembg 可选）→ 裁切 → 900×1200 统一画布 → WebP(alpha) → `manifest.json`。
- 舞台质感：立绘底部羽化、接触阴影、统一环境色层、聚焦高亮、慌张抖动（尊重 `prefers-reduced-motion`）。
- `backend/requirements-art.txt`：可选美术依赖，主镜像不安装。

### Changed
- 版本 1.3.1；pytest 68 → **75**（新增资产管线 7 条）。
- `requirements.txt` 增加 Pillow（仅做资产规范化需要）。

## [1.3.0] - 2026-12-12

### Added
- **牛皮纸卷宗前情提要**：时间 / 地点 / 你的身份 / 随行人员（助理、警员）/ 案件 / 嫌疑人立绘 / 调查目标。
- **场景舞台**：所有角色站在同一案发现场；头顶动态光环 = 有新对话，聊过即消失；点击角色镜头聚焦、其他人虚化，底部滑出对话抽屉。
- **全屏记录**：右下角“记录”按钮 → 前情提要 + 全部对话回放，右上角 × 关闭。
- **指认门槛**：右上角“指认凶手”，输入姓名；未集齐凶手关联物证时会被驳回（`locked`），成功后可选“继续剧本 / 结束”。
- **幕完成度**：必须与本幕所有角色交谈并找齐本幕物证，才能「进入下一幕」；场景切换有淡入过渡。
- 立绘新增 `view=figure`（透明背景，用于舞台站位）。

### Changed
- 版本 1.3.0；pytest 65 → **68**；README 截图更新为 8 张新界面。

## [1.2.0] - 2026-12-12

### Added
- **前情提要页**：进入小说先看「你是谁 / 发生了什么 / 嫌疑人立绘 / 调查目标」，再开始调查。
- **程序化立绘**：每位角色独立 SVG 立绘（含主角“你”），有外貌描写则解析（发色/发型/眼镜/白大褂/围裙/礼帽…），无描写走统一动画画风。
- **案发现场场景**：5 套房间（书房/宴会厅/灯塔/仓库/事务所）× 5 种时间（黄昏/午夜/黎明/白天/雨夜），随幕切换并淡入。
- **真图插槽**：`backend/data/art/{book_id}/角色名.png` 或 `scene_{act}.png` 自动覆盖 SVG。
- 右键能看：`/api/art/portrait|scene|player`、`/api/books/{id}/briefing`。
- 三本预置书补 `briefing`、角色 `appearance`、每幕 `scene/time_of_day`。
- 轻量迁移 `db/migrate.py`：旧库启动时自动补列（SQLite/PostgreSQL）。

### Changed
- 版本 1.2.0；pytest 58 → **65**（新增美术/场景 5 条）；README 换成 8 张真实截图。

## [1.1.0] - 2026-12-11

### Added
- **分幕校对页**：`GET/PUT /api/books/{id}/acts`；前端可改幕名/玩家目标、把事件移到其它幕；
  保存后同步 `beats.act_idx`、记忆分幕、物证分幕，并夹紧已有会话的当前幕。
- 两本新预置世界，验证跨作家分幕：
  - 《雾港三封信》`multi_thread`（书信体 / 多叙述者 / 5 幕）
  - 《雨夜事务所》`episodic`（双案并案 / 3 幕）
- `scripts/seed_check.py`、`scripts/review_check.py`、`scripts/import_check.py`、
  `scripts/ollama_adapter_check.py`、`scripts/fake_ollama.py`（适配器验证，无需下载模型）
- 5 条分幕校对测试（移动事件 / 空幕拒绝 / 非法幕号 / 改名持久化 / 三种风格覆盖）

### Fixed（真实模型实测暴露）
- **SQLite `database is locked`**：编译持锁时缓存写失败导致抽取静默降级 →
  WAL + `busy_timeout=30000`、缓存读写容错、bakeoff 先提交。
- 模型抽出的名字带标点（“沈砚：”）→ 清洗 + 相似名合并 + 保留最长名。
- 物证出现单字（“灰”）→ 长度/停用词过滤。
- 4B 把思考过程当台词输出 → few-shot + `sanitize_reply` + 失败回退模板（trace 显示 `[清洗]`）。
- 缓存 key 纳入 `num_predict` 并升级到 v2（避免命中旧坏回复）。
- 编译期间 `keep_alive=10m`，NPC 生成上限 200 tokens（延迟 24s → 5s）。

### Changed
- 新增 `GET /api/admin/cache`（缓存条数/命中次数），设置页展示；便于答辩举证。
- 新增 `GET /api/sessions/{id}/export`：一键导出 Markdown 审讯记录（含每步决策链），游戏页按钮“导出记录”。
- 完成 8B 实测：编译 82.5s / 6 幕 / 37 事件；显存 6507 MiB；对话 5.2s 首轮、0.8s 热态。
  `demo` 档位对话模型默认改为 `qwen3:8b`；Ollama 增加 `repeat_penalty` 防止 JSON 循环。
- Docker 实测通过（29.10.1 / Compose v5.8.1）：
  - 全容器（api+db+ollama）`mock` 模式：3 本种子、全链路、导出均通过；
  - `host-ollama` 方案：容器访问宿主机 Ollama 200，`demo` 档位真实回复，缓存 2 条/命中 1 次。
  - 修复：ollama 不再向宿主机暴露 11434（避免与本机 Ollama 冲突）；
    Dockerfile 支持 `PIP_INDEX_URL` 构建参数（国内镜像源）。
- Playwright 截图脚本 `scripts/ui_shots.mjs` + `docs/assets/` 四张真实截图（本机 Edge 渲染）。
- pytest 34 → **57**（校对 5 + 前端 3 + 合并/清洗 8 + 缓存容错/统计 2 + 部署 4）；`test_api` 按书名选书。
- 新增 `scripts/doctor.py` 环境自检、`scripts/books_check.py` 三本书端到端检查、
  `scripts/model_probe.py` / `vram_probe.py` / `real_compile_check.py`。
- 默认 `LLM_PROFILE=mock`（clone 即玩），文档同步。

## [1.0.0] - 2026-12-11

### Added
- 小说编译流水线：章节切分 → 段落感知切片 → 角色/物证/事件抽取 → 归并 → 确定性分幕 → 落库
- 三道防剧透闸门：幕锁（物理隔离）、信任门、证据门；输入/输出双守卫
- NPC Agent：感知 → 记忆检索 → 决策（信任/慌张）→ 生成 → 守卫，全程可追踪
- 四种模型档位：`mock` / `dev`(qwen3:4b) / `demo`(qwen3:8b) / `api`(OpenAI 兼容)
- LLM 响应缓存（prompt-hash）与编译缓存（source MD5）
- 零构建前端：书架、导入进度、三栏审讯、SVG 关系图、Agent 决策日志
- 预置原创短篇《灰烬庄园的午夜钟声》（离线可玩）
- Docker Compose：api + postgres + ollama（可选 models profile）
- 34 条 pytest、ruff、GitHub Actions CI
- 评估脚本：`eval_spoiler.py`（30 条攻击问句）、`eval_extraction.py`、`bakeoff.py`
- 文档：架构 / UML / IR 规范 / 决策记录 / 评估报告 / 3 分钟路演脚本

### Notes
- 8GB 显存机器默认 `keep_alive=0`，请求结束即释放显存；打游戏前运行 `scripts/game_mode.ps1`
