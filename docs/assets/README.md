# 截图目录

把演示截图放在这里（建议 4 张，PNG，宽 1400px 左右）：

| 文件名 | 内容 |
|---|---|
| `shelf.png` | 书架：三本预置书 + 导入框 |
| `interrogation.png` | 三栏审讯 + 右栏 Agent 决策日志 |
| `interrogation-empty.png` | 刚进入游戏的空态（可作对比图） |
| `evidence.png` | 搜索 / 出示物证后 NPC 的反应 |
| `review.png` | 分幕校对页（事件改归属 / 改幕名） |

截图由 Playwright 驱动本机 Edge 生成（`scripts/ui_shots.mjs` 可选，需 `npm i -D playwright`）。

README 顶部引用示例：

```markdown
![书架](docs/assets/shelf.png)
```

注意：截图里不要出现受版权保护的原文大段内容（见根目录 `NOTICE.md`）。
