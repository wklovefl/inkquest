# Contributing

## 本地开发

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
pytest -q
uvicorn app.main:app --app-dir backend --reload
```

默认 `LLM_PROFILE=mock`，不需要 GPU / API Key。接入本地模型请参考 README §2.2。

## 提交前检查

```bash
python -m ruff check backend/app backend/tests tools
python -m pytest -q
python tools/eval_spoiler.py
```

## 代码约定

- `backend/app/domain/schemas.py` 是前后端与编译器的唯一契约，改字段必须同步 `docs/IR.md`。
- 任何新的模型供应商实现 `LLMClient` 接口，并在 `llm/factory.py` 注册。
- 分幕逻辑改动必须补 `backend/tests/test_stage_planner.py`。
- 守卫规则改动必须跑 `tools/eval_spoiler.py`，剧透拦截率不得低于 95%，误伤率不得高于 5%。
- 不要把 `.env`、`backend/data/private/`、`*.db` 提交进仓库。

## 版权

本项目不接收任何第三方版权小说全文或其编译结果。示例文本必须是原创或公有领域作品。
