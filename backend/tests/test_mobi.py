from __future__ import annotations

import asyncio
import struct

import pytest

from app.compiler.mobi import (
    MobiError,
    _trim_trailing,
    html_to_text,
    looks_like_mobi,
    palmdoc_decompress,
    parse_mobi,
)


def build_mobi(
    payload: bytes,
    *,
    text_length: int,
    title: str = "雾港测试",
    author: str = "测试作者",
    codepage: int = 65001,
    compression: int = 1,
    crypto: int = 0,
    version: int = 4,
    exth: bool = True,
    trail_flags: int = 0,
) -> bytes:
    """Build a minimal PalmDB/MOBI file for parser tests."""
    header_len = 0xE8
    title_bytes = title.encode("utf-8")
    author_bytes = author.encode("utf-8")
    exth_data = b""
    if exth:
        entries = []
        for etype, value in ((100, author_bytes), (503, title_bytes)):
            entries.append(struct.pack(">LL", etype, len(value) + 8) + value)
        body = b"".join(entries)
        exth_data = b"EXTH" + struct.pack(">LL", 12 + len(body), len(entries)) + body
    header_end = 0x10 + header_len
    title_offset = header_end + len(exth_data)
    record0 = bytearray(title_offset + len(title_bytes))
    struct.pack_into(">H", record0, 0x00, compression)
    struct.pack_into(">L", record0, 0x04, text_length)
    struct.pack_into(">H", record0, 0x08, 1)
    struct.pack_into(">H", record0, 0x0A, 4096)
    struct.pack_into(">H", record0, 0x0C, crypto)
    record0[0x10:0x14] = b"MOBI"
    struct.pack_into(">L", record0, 0x14, header_len)
    struct.pack_into(">L", record0, 0x18, 2)
    struct.pack_into(">L", record0, 0x1C, codepage)
    struct.pack_into(">L", record0, 0x24, version)
    struct.pack_into(">L", record0, 0x54, title_offset)
    struct.pack_into(">L", record0, 0x58, len(title_bytes))
    struct.pack_into(">L", record0, 0x80, 0x40 if exth else 0)
    struct.pack_into(">H", record0, 0xF2, trail_flags)
    record0[header_end : header_end + len(exth_data)] = exth_data
    record0[title_offset : title_offset + len(title_bytes)] = title_bytes

    count = 2
    record0_offset = 78 + 8 * count + 2
    record1_offset = record0_offset + len(record0)
    pdb = bytearray(record0_offset)
    pdb[60:64] = b"BOOK"
    pdb[64:68] = b"MOBI"
    struct.pack_into(">H", pdb, 76, count)
    struct.pack_into(">L", pdb, 78, record0_offset)
    struct.pack_into(">L", pdb, 86, record1_offset)
    return bytes(pdb) + bytes(record0) + payload


def sample_html() -> str:
    return (
        "<html><head><title>标题</title><style>p{color:red}</style></head><body>"
        "<h1>第一章 雾港</h1>"
        "<p>雾港的夜很冷，码头上全是雾。</p>"
        "<p>老周在灯塔里擦灯罩 &amp; 等白鸥号进港。</p>"
        "<p>林素在报关行改舱单；陈默在甲板上抽烟。</p>"
        "<script>steal()</script>"
        "</body></html>"
    )


def test_palmdoc_decompress_literal_backref_and_space() -> None:
    assert palmdoc_decompress(b"\x03abc\x80\x1b") == b"abcabcabc"
    assert palmdoc_decompress(b"\xc1") == b" A"


def test_trim_trailing_multibyte_and_entry() -> None:
    assert _trim_trailing(b"hello\x00", 0x01) == b"hello"
    assert _trim_trailing(b"hello\x00\x00\x83", 0x02) == b"hello"


def test_html_to_text_strips_markup_scripts_and_keeps_paragraphs() -> None:
    text = html_to_text("<p>第一段</p><script>bad()</script><p>第二段 &amp; 结尾</p>")
    assert "第一段" in text and "第二段 & 结尾" in text
    assert "bad()" not in text and "<p>" not in text
    assert "\n" in text


def test_parse_mobi_metadata_and_html() -> None:
    html = sample_html()
    payload = html.encode("utf-8")
    data = build_mobi(payload, text_length=len(payload))
    assert looks_like_mobi(data)
    book = parse_mobi(data)
    assert book.title == "雾港测试"
    assert book.author == "测试作者"
    assert "第一章 雾港" in book.text
    assert "老周在灯塔里擦灯罩 & 等白鸥号进港。" in book.text
    assert "<p>" not in book.text and "steal()" not in book.text


def test_parse_mobi_palmdoc_compressed() -> None:
    payload = b"\x03abc\x80\x1b" * 8 + b"\x04defg"
    uncompressed_len = 8 * 9 + 4
    data = build_mobi(payload, text_length=uncompressed_len, compression=2, exth=False)
    book = parse_mobi(data)
    assert "abcabcabc" in book.text and "defg" in book.text


def test_parse_mobi_rejects_encrypted_and_unsupported() -> None:
    payload = sample_html().encode("utf-8")
    with pytest.raises(MobiError, match="加密"):
        parse_mobi(build_mobi(payload, text_length=len(payload), crypto=1))
    with pytest.raises(MobiError, match="HUFF"):
        parse_mobi(build_mobi(payload, text_length=len(payload), compression=17480))
    with pytest.raises(MobiError):
        parse_mobi(b"not a mobi file")


async def test_upload_mobi_extracts_metadata_and_compiles(client) -> None:
    payload = sample_html().encode("utf-8")
    data = build_mobi(payload, text_length=len(payload), title="雾港测试书", author="墨案作者")
    resp = await client.post(
        "/api/books/upload",
        files={"file": ("随便的名字.mobi", data, "application/octet-stream")},
    )
    assert resp.status_code == 200, resp.text
    info = resp.json()
    assert info["title"] == "雾港测试书"
    assert info["job_id"]
    job = {}
    for _ in range(100):
        job = (await client.get(f"/api/jobs/{info['job_id']}")).json()
        if job["status"] in ("done", "failed"):
            break
        await asyncio.sleep(0.05)
    assert job.get("status") == "done", job
    book = (await client.get(f"/api/books/{info['book_id']}")).json()
    assert book["title"] == "雾港测试书"
    assert book["author"] == "墨案作者"


async def test_upload_mobi_rejects_drm_and_bad_file(client) -> None:
    payload = sample_html().encode("utf-8")
    drm = build_mobi(payload, text_length=len(payload), crypto=1)
    resp = await client.post(
        "/api/books/upload", files={"file": ("drm.mobi", drm, "application/octet-stream")}
    )
    assert resp.status_code == 400
    assert "加密" in resp.json()["error"]["message"]
    bad = await client.post(
        "/api/books/upload", files={"file": ("bad.mobi", b"hello", "application/octet-stream")}
    )
    assert bad.status_code == 400
    assert "MOBI" in bad.json()["error"]["message"]
