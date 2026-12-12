# ART BIBLE · 墨案美术规范（v1）

> 目标：让 3 本预置书 + 动态导入书在同一个“墨案”世界里看起来像同一部作品。
> 原则：**先统一，再精美**；宁可 6 张一致，不要 20 张各画各的。

---

## 1. 画风锚点（所有生成都必须带）

**STYLE BLOCK（正向，直接粘贴）**

```text
vintage watercolor illustration with fine copperplate etching lines, muted sepia and ink palette,
soft paper grain, restrained shadows, 1930s detective storybook, cinematic composition,
hand-painted texture, subtle vignette, no text, no watermark
```

**NEGATIVE（反向，直接粘贴）**

```text
text, watermark, signature, logo, extra fingers, deformed hands, modern objects, smartphone,
neon, glossy anime, 3d render, photorealistic, lowres, cropped head, multiple views,
background clutter, ground shadow, hard cutout edges
```

**立绘构图约束（每个角色都加）**

```text
upper body portrait, standing straight, slight 3/4 turn, arms relaxed, plain warm off-white background,
neutral rim light, clean silhouette, no ground shadow, no props overlapping the body, no text
```

---

## 2. 一致性铁律（比 prompt 更重要）

1. **先做 1 张风格锚点图**：选严伯或顾行舟，确认线条/纸张/年代感，再批量。
2. **优先“角色合影”**：每本书 3 个嫌疑人 + 你是 4 人，先出一张 `character lineup sheet, four characters standing in a row, evenly spaced, same scale, plain off-white background, no overlap, no text`，再按等距裁切。合影是统一画风与身高比例的最强手段。
3. **固定 seed**（若工具支持）+ 固定 STYLE BLOCK + 固定画布比例。
4. **同媒介**：人物是插画，背景也必须是插画/水彩；不要照片背景 + 插画人物。
5. **不要写具体艺术家名字**（版权与风格漂移风险），用“1930s detective storybook / copperplate etching”这类描述。

---

## 3. 角色 Prompt（12 个）

> 命名必须与数据库完全一致（`严伯.webp`、`阿棠.webp`…），否则不会覆盖。

### 《灰烬庄园的午夜钟声》
风格前缀：`Victorian gothic manor mystery, 1920s aristocratic attire,`

| 文件 | Prompt 主体 |
|---|---|
| `严伯.webp` | an elderly Chinese butler in his sixties, silver hair combed back, deep grey changshan robe, candle wax stains on one cuff, an old silver ring on his right hand, restrained sorrowful expression |
| `阿棠.webp` | a nineteen-year-old Chinese maid, shoulder-length black hair tied with a blue cloth ribbon, faded beige apron over a dark dress, thin calloused fingers, timid alert eyes |
| `顾行舟.webp` | a Chinese doctor in his thirties, short black hair, thin round spectacles, white lab coat over a dark wool coat, calm analytical gaze |
| `你.webp` | a Chinese investigator in a dark trench coat and fedora, small notebook in hand, neutral determined expression |

### 《雾港三封信》
风格前缀：`Showa era foggy harbor town, melancholic vintage coat,`

| 文件 | Prompt 主体 |
|---|---|
| `老周.webp` | a lighthouse keeper in his fifties, grey-white hair, worn padded jacket, machine oil stains on his hands, one eye watery from sea wind |
| `林素.webp` | a Chinese customs clerk in her thirties, ear-length short hair, dark blue uniform with a brass customs badge, composed guarded expression |
| `陈默.webp` | a ship's first mate in his forties, buzz cut, fresh stubble, scuffed leather jacket, sly smile |
| `老许.webp` | a port policeman in his fifties, heavy coat and flashlight, tired honest face |

### 《雨夜事务所》
风格前缀：`1940s film noir detective office, trench coat, rainy night,`

| 文件 | Prompt 主体 |
|---|---|
| `阿梨.webp` | a young Chinese assistant in her early twenties, ponytail, beige knit sweater, notepad and pencil in pocket, bright curious eyes |
| `周姨.webp` | a Chinese housemaid in her fifties, hair in a bun, dark apron, hands habitually wiping on the apron, cautious kind face |
| `顾明远.webp` | a Chinese lawyer in his forties, slicked-back hair, gold-rimmed glasses, charcoal suit, brass-cornered briefcase, polite smile |
| `小赵.webp` | a young Chinese constable, short hair, dark uniform, slow but reliable expression |

---

## 4. 场景 Prompt（9 张，1600×900）

> 场景里**不要出现人物**、不要文字；人物由前端站立。

| 文件 | Prompt 主体 |
|---|---|
| `scene_1.webp`（灰烬·宴会厅·黄昏） | grand Victorian manor dining hall, long table, chandelier with candles, tall windows, dusk light, empty room, no people |
| `scene_2.webp`（灰烬·书房·午夜） | 1920s manor study, tall bookshelves, desk with a lamp, fireplace embers, locked window, midnight blue shadows, empty room |
| `scene_3.webp`（灰烬·书房·黎明） | same manor study at cold dawn, pale light through frosted window, ash in the fireplace, empty room |
| `scene_1.webp`（雾港·码头·黄昏） | foggy harbor warehouse at dusk, stacked crates, hanging crane hook and chain, large sliding door, wet floor, no people |
| `scene_2.webp`（雾港·灯塔·午夜） | lighthouse lamp room at night, giant lamp and rotating beams, spiral iron stairs, sea fog, no people |
| `scene_3.webp`（雾港·仓库·黎明） | harbor warehouse at pale dawn, hook and coiled rope, puddles reflecting cold light, no people |
| `scene_1.webp`（事务所·雨夜） | 1940s detective office at rainy night, wooden desk, typewriter, rain-streaked window, green banker lamp, no people |
| `scene_2.webp`（事务所·深夜） | same office deeper in the night, single desk lamp, long shadows, filing cabinet, no people |
| `scene_3.webp`（事务所·黎明） | same office at grey morning, cold window light, empty chair, scattered papers, no people |

> `scene_1..N` 是“按幕覆盖”，优先级高于按“场景_时间”命名的文件。

---

## 5. 生成与资产化流程

### 5.1 云端（推荐，零显存）
1. 用任意文生图服务（FLUX / Qwen-Image / SD API，具体以官方文档为准），先出 1 张锚点图。
2. 用 **STYLE BLOCK + 角色/场景主体 + 构图约束 + NEGATIVE** 批量生成。
3. 若服务支持参考图/图像编辑，用它锁定画风与角色一致性。
4. 把原图放到 `art_src/<book>/`（不要提交这个目录）。

### 5.2 本地 SDXL（可选，离线）
```powershell
.\scripts\game_mode.ps1          # 先停 Ollama，腾出显存
# 启动 ComfyUI / SD WebUI，用同样的 prompt 与 seed 出图
# 出完图关闭 SD，再 .\scripts\dev.ps1 恢复游戏
```

### 5.3 洗成游戏资产（去背 + 统一画布 + WebP + manifest）
```powershell
pip install "rembg[cpu]"        # 仅首次；主环境不需要
python tools/art_pack.py --book 1 --kind portrait --raw art_src/ashcroft
python tools/art_pack.py --book 1 --kind scene --raw art_src/ashcroft/scenes
```
- 输出：`backend/data/art/1/严伯.webp`（900×1200，透明底，底边对齐，头顶 6% 留白）
- 场景：`backend/data/art/1/scene_1.webp`（1600×900，cover 裁切）
- 同时生成 `manifest.json`（模型、prompt 哈希、seed、授权、生成时间）

### 5.4 验收
1. 浏览器打开 `/api/art/portrait/1/严伯.svg` → 实际返回 **image/webp**（文件覆盖生效）。
2. 舞台上人物不飘（接触阴影）、底部不生硬（羽化）、大小一致。
3. 三本书并排看，画风一致。

---

## 6. 质量检查清单（人工过一遍）

- [ ] 手指/手部没有多余指节（半身像尽量藏手）
- [ ] 眼线高度一致，头顶留白一致
- [ ] 衣领/肩线没有断裂，发丝边缘没有白边
- [ ] 背景纯色且无文字/签名/水印
- [ ] 没有现代物件（手机、拉链、塑料椅）
- [ ] 三个人物的画风、笔触、饱和度接近
- [ ] 透明底四角没有残留灰边

---

## 7. 授权与隐私

- 只把“外貌摘要”发给云端，**不要上传小说全文**。
- 保留 `manifest.json`；答辩时能说明模型、时间、授权来源。
- 不使用具体艺术家名字；不使用“仿某画师”类 prompt。
- 生成图与 prompt 的商用/再分发条款以服务商为准。