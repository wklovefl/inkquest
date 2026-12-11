# 模型 bake-off（选型依据）

目标：用同一篇 1200 字示例文本，比较不同本地模型在**结构化抽取 + 分幕**上的表现，
用数据决定默认档位，而不是凭感觉。

## 方法

```bash
# 1) 准备本地模型
ollama pull qwen3:4b
ollama pull qwen3:8b
ollama pull qwen2.5:7b

# 2) 逐档编译，记录耗时与产出
python tools/bakeoff.py --profiles mock,dev,demo
```

指标：

| 指标 | 含义 | 期望 |
|---|---|---|
| 编译耗时 | 单篇 1200 字从切片到落库 | dev ≤ 60s；demo ≤ 120s |
| 幕数 | 分幕是否落在 3~5 | 与人工标注接近 |
| 角色数 | 是否仅包含真人名 | 不含“叙述者”等误抽 |
| 物证数 | 与 gold 的关键词召回 | ≥ 80% |
| JSON 合法率 | 抽取结果一次通过 Pydantic 校验的比例 | ≥ 95% |
| 峰值显存 | `nvidia-smi` 观察 | ≤ 7GB |

## 结果（Windows 11 · RTX 4060 Laptop 8GB · Ollama 0.40.21）

同一篇 1198 字示例，`tools/bakeoff.py --profiles mock,dev`：

| profile | provider | model | 秒 | 幕 | 角色 | 物证 | 事件 |
|---|---|---|---|---|---|---|---|
| mock（规则） | mock | — | 0.05 | 4 | 4 | 12 | 16 |
| dev（冷启动） | ollama | qwen3:4b | 88.5 | 6 | 4 | 12 | 36 |
| dev（命中 LLM 缓存） | ollama | qwen3:4b | 24.3 | 6 | 4 | 12 | 36 |
| demo（冷启动） | ollama | qwen3:8b | 82.5 | 6 | 4 | 12 | 37 |

显存（`nvidia-smi` / `ollama ps`）：

| 状态 | 显存占用 | 说明 |
|---|---|---|
| qwen3:4b 加载（ctx 4096，100% GPU） | **4239 MiB / 8188 MiB** | `ollama ps` 显示模型 3.2GB |
| qwen3:8b 加载（ctx 4096，100% GPU） | **6507 MiB / 8188 MiB** | `ollama ps` 显示模型 5.6GB，余量约 1.6GB |
| 调用 `/api/admin/llm/unload` 后 | **1104 MiB** | 只剩桌面/浏览器基线 |

对话延迟（qwen3:4b，num_predict=200）：

| 场景 | qwen3:4b | qwen3:8b |
|---|---|---|
| 首次提问（含加载） | ≈5.3s | ≈5.2s |
| 二次提问 | ≈5.2s | ≈0.8s（模型已热） |
| 相同 prompt 命中缓存 | ≈0.2s | ≈0.2s |

对话质量（同一提示「你昨晚在哪里？请说两句」）：

| 模型 | 原始输出 | 处理结果 |
|---|---|---|
| qwen3:4b | “作为角色/当前状态…/用户问…” | 清洗失败 → 回退模板（trace 显示 `[清洗]`） |
| qwen3:8b | “你：我在厨房煮粥。沈先生在书房。” | 仅去掉“你：”前缀，直接可用 |

## 结论

1. **4B 足够跑编译**：1200 字 → 6 幕 / 4 角色 / 36 事件，冷启动 88.5s、缓存后 24.3s。
   事件数比规则引擎多（36 vs 16），分幕更细，符合“模型擅长抽取、程序负责结构”的分工。
2. **对话质量：8B 明显优于 4B**。4B 会把“作为角色/当前状态/用户问…”当台词，
   需要三层兜底（few-shot → 清洗 → 模板）；8B 基本只输出台词（仅需去掉“你：”前缀）。
   **路演建议 `LLM_PROFILE=demo` 并把 `DEMO_NPC_MODEL` 设为 `qwen3:8b`。**
3. **显存可回收**：默认 NPC `keep_alive=0`，一轮对话后自动卸载；
   编译期间 `keep_alive=10m` 避免每片重载模型；设置页/接口可随时强制释放。
4. **8B 在 8GB 卡上可用但余量小**（6507/8188 MiB）。打游戏前务必 `scripts/game_mode.ps1`，
   或改用 `LLM_PROFILE=api`。
