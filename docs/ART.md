# 美术系统（立绘 / 场景）

> 生成用的统一画风、12 个角色 / 9 个场景的英文 Prompt、验收清单：见 [`ART_BIBLE.md`](ART_BIBLE.md)。

## 为什么用程序化 SVG

- **离线**：不下载模型、不占显存，`mock` 档位也能出图。
- **确定性**：`seed = sha256(book_id + 角色名)`，同一角色永远同一张脸。
- **可版本化**：SVG 是纯文本，能进 Git、能 diff。
- **可替换**：`backend/data/art/` 里放真图即可自动覆盖（见下）。

## 立绘

`app/art/portrait.py`，420×560：

| 层 | 内容 |
|---|---|
| 背景 | 渐变 + 光晕 + 暗角 + 角落框线 |
| 头发 | 短片/长发/马尾/盘发/辫子/卷发/寸头/光头，按外貌或角色自动选 |
| 脸 | 动画赛璐璐风：双眼高光、眉、鼻、嘴；长者自动缩小眼睛并加皱纹 |
| 服装 | 白大褂 / 围裙 / 西装 / 风衣 / 长衫 / 马甲 / 礼服 / 制服 |
| 配饰 | 眼镜 / 单片镜 / 礼帽 / 烟斗 / 围巾 / 怀表 / 伤疤 / 胡子 |
| 名牌 | 名字 + 身份（`view=card/head` 时自动裁掉） |

外貌解析（`app/art/attributes.py`）：

- 发色：黑/银/白/灰/棕/栗/金/红/蓝/绿/紫
- 发型：短/长/马尾/盘发/辫/卷/寸头/光头
- 服装/职业：医生=白大褂、女仆=围裙、律师=西装、侦探=风衣、管家=马甲、警=制服
- 年龄：十九/二十/年轻/三十/四十/中年/五十/六十/花白

> 有 `appearance` 就忠于原文；没有就按角色模板 + 统一画风兜底。

视图参数：`?view=full`（默认）、`?view=card`（前情提要卡片）、`?view=head`（圆形头像）、`?view=figure`（透明背景，舞台站位）。

## 场景

`app/art/scene.py`，1600×900，5 套房间 × 5 种时间：

| scene | 适用 |
|---|---|
| `study` | 书房 / 书桌 / 账册 / 信纸 |
| `hall` | 宴会厅 / 长桌 / 吊灯 |
| `lighthouse` | 灯塔 / 海雾 / 光束 / 旋梯 |
| `warehouse` | 仓库 / 货箱 / 吊钩 / 缆绳 |
| `office` | 事务所 / 打字机 / 雨窗 / 当铺 |

时间：`dusk 黄昏`、`night 午夜`、`dawn 黎明`、`day 白天`、`rain 雨夜`。

每幕由 `acts.scene` 与 `acts.time_of_day` 决定；**导入的书**由编译流水线根据事件地点/时间自动推断，并可在「分幕校对」页修正。

## 换成真图 / AI 图（插槽）

把文件放到：

```
backend/data/art/{book_id}/
├─ 严伯.png            # 角色立绘（按角色名）
├─ scene_2.png         # 第 2 幕场景（优先）
└─ study_night.png     # 按「场景_时间」匹配
```

支持 `.png / .jpg / .jpeg / .webp`。

优先级：**文件覆盖 > SVG**（角色、随行人员、“你”、场景一致）。刷新页面即可（URL 带 `?v=act` 用于换幕；换图后建议强刷或加版本参数）。

## 已内置美术包

| 书 | 立绘 | 场景 | 说明 |
|---|---|---|---|
| 灰烬庄园的午夜钟声（1） | 阿棠 / 严伯 / 周姨 / 顾明远 + 你 | 3 幕 | 水彩版画 |
| 雾港三封信（2） | 老周 / 林素 / 陈默 / 老许 + 你（复用） | 5 幕 | 仓库 / 灯塔，含时间派生 |

每本书带 `manifest.json`（尺寸、sha256、来源），生成脚本见 `tools/art_pack.py`。

## API

| 接口 | 说明 |
|---|---|
| `GET /api/books/{id}/briefing` | 前情提要 + 嫌疑人 + 立绘 URL |
| `GET /api/art/portrait/{book_id}/{name}.svg?view=head|card|full` | 角色立绘 |
| `GET /api/art/player/{book_id}.svg` | “你”的立绘 |
| `GET /api/art/side/{book_id}/{name}.svg` | 随行人员（companion）立绘，同样支持真图覆盖 |
| `GET /api/art/scene/{book_id}/{act_idx}.svg` | 当前幕场景 |

SVG 响应带 `Cache-Control: public, max-age=86400`，真图走 `FileResponse`。

## 局限与升级路径

1. 目前是扁平赛璐璐风，不是照片级；胜在离线、快、可复现。
2. 想要更高画质：把 SD/ComfyUI 或云端生成的图按上面的命名放进去，代码零改动。
3. 场景目前是“舞台式”构图；后续可按 `clues.room` 生成更细的物件特写。

## 更高画质的替代方案（按成本从低到高）

| 方案 | 画质 | 硬件/成本 | 集成方式 | 适合 |
|---|---|---|---|---|
| **① 现成美术包**（CC0/购买立绘） | 高（人工绘制） | 0 显存，几十~几百元 | 按 `data/art/{book}/角色名.png` 放入 | 预置书、答辩演示 |
| **② 本地 SDXL-Turbo / SD1.5** | 中高（AI 插画） | 6~8GB 显存，首次下载 6~10GB | 另起 ComfyUI/SD WebUI 服务，写图到 `data/art/` | 想完全离线 + 可批量 |
| **③ 云端图像 API**（gpt-image / SD API / 即梦等） | 很高 | 按张计费，需 Key | 生成后落盘到 `data/art/`，或加一个 `RemoteProvider` | 追求效果、可联网 |
| **④ 微调/风格 LoRA** | 稳定统一 | 训练 1~2 天；推理仍需 SD | 先做一个“柯南风”LoRA，再批量生成立绘 | 长期产品化 |

**建议路线**：答辩先用 ①（挑 3~5 张关键立绘/场景），代码零改动；如果要做成产品，再上 ②/③ + 队列缓存（同一角色只生成一次）。
本项目已经预留 `data/art/` 覆盖机制，任何方案生成的图都能直接接入。


## 资产管线（tools/art_pack.py）

```powershell
pip install "rembg[cpu]"   # 仅做去背时需要
python tools/art_pack.py --book 1 --kind portrait --raw art_src/ashcroft
python tools/art_pack.py --book 1 --kind scene --raw art_src/ashcroft/scenes
```

- 立绘：去背 → 裁掉透明边 → 等比缩放 → 900×1200、底部对齐、头顶 6% 留白 → WebP（alpha）
- 场景：cover 裁切成 1600×900 → WebP
- 自动写 `backend/data/art/{book}/manifest.json`（模型/prompt hash/seed/授权/时间）

`rembg` 是可选依赖；主 API 镜像不需要它（见 `backend/requirements-art.txt`）。


## 已内置资产（灰烬庄园 · book_id=1）

| 文件 | 尺寸 | 说明 |
|---|---|---|
| `严伯.webp` / `阿棠.webp` / `顾行舟.webp` / `你.webp` | 900×1200 | rembg(isnet) 去背、底边对齐、头顶 6% 留白 |
| `scene_1.webp` | 1600×900 | 宴会厅 · 黄昏 |
| `scene_2.webp` | 1600×900 | 书房 · 午夜 |
| `scene_3.webp` | 1600×900 | 书房 · 黎明（由 scene_2 调色派生） |
| `manifest.json` | — | 来源 / 模型 / 去背 / sha256 / 画布 |

原始生成图在 `backend/data/art/src/`，已在 `.gitignore` 中排除，不随仓库分发。
