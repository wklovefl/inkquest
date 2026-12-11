from app.compiler.chunker import chunk_text, split_chapters


def test_split_chapters_by_chinese_headings():
    text = "第一章 雪夜\n雪下得很大。\n第二章 钟声\n钟响了十二下。\n第三章 灰烬\n一切都结束了。"
    chapters = split_chapters(text)
    assert len(chapters) == 3
    assert chapters[0][0].startswith("第一章")
    assert "雪下得很大" in chapters[0][1]


def test_split_chapters_fallback_single():
    chapters = split_chapters("没有章节标题的一段文本。")
    assert len(chapters) == 1
    assert chapters[0][0] == "全文"


def test_chunk_text_respects_window_and_covers_text():
    text = ("这是一个句子。" * 400)  # 2800 chars
    chunks = chunk_text(text, size=1000, overlap=100)
    assert len(chunks) >= 3
    assert all(len(c) <= 1100 for c in chunks)
    assert chunks[0].startswith("这是一个句子")
    assert chunks[-1].endswith("。")


def test_chunk_text_short_input():
    assert chunk_text("短文本") == ["短文本"]
    assert chunk_text("") == []
