## 这个 PR 做了什么

<!-- 一句话 -->

## 检查清单

- [ ] `python -m ruff check backend/app backend/tests tools` 通过
- [ ] `python -m pytest -q` 全绿
- [ ] `python tools/eval_spoiler.py` 剧透拦截率 ≥ 95%、误伤率 ≤ 5%
- [ ] 若改动 IR / 分幕：同步更新 `docs/IR.md` 与 `test_stage_planner.py`
- [ ] 若改动前端：手动点过 书架 → 导入 → 审讯 → 搜证 → 出示 → 推进 → 校对
- [ ] 没有提交 `.env`、`*.db`、`backend/data/private/`、第三方版权文本
