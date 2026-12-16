from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"


def _read(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def test_every_dom_id_used_by_js_exists_in_html():
    js = _read("app.js")
    html = _read("index.html")
    ids = set(re.findall(r'\$\("#([A-Za-z0-9_-]+)"\)', js))
    missing = [dom_id for dom_id in sorted(ids) if f'id="{dom_id}"' not in html]
    assert not missing, f"app.js references missing ids: {missing}"


def test_review_view_is_wired():
    html = _read("index.html")
    js = _read("app.js")
    assert 'id="viewReview"' in html
    assert "openReview" in js and "saveReview" in js
    assert "/acts" in js


def test_no_inline_secrets_in_frontend():
    for name in ("app.js", "index.html"):
        text = _read(name).lower()
        assert "api_key" not in text
        assert "sk-" not in text


def test_dense_stage_and_graph_controls_are_wired():
    html = _read("index.html")
    js = _read("app.js")
    for dom_id in (
        "charFilter", "stageTools", "stageZoom", "btnStageZoomIn",
        "btnStageZoomOut", "btnStageReset", "btnGraphScope", "graphNote",
    ):
        assert f'id="{dom_id}"' in html, dom_id
    for token in ("stageMetrics", "focusStageOn", "zoomStageAt", "pointerdown", "graphShowAll"):
        assert token in js, token
