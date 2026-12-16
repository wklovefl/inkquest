"""Minimal dependency-free extractor for DRM-free MOBI / PalmDOC books.

Supports:
- PalmDOC text compression 1 (none) and 2 (LZ77)
- Text encodings UTF-8 (65001) and Windows-1252 (1252), with GBK fallback
- MOBI header title / EXTH title+author metadata
- HTML/XML markup to plain text (paragraph preserving)

Rejects encrypted/DRM files and HUFF/CDIC (17480) compression with clear errors.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser


class MobiError(ValueError):
    """Raised when a MOBI file cannot be parsed."""


@dataclass
class MobiBook:
    title: str
    author: str
    text: str


_CODEPAGES = {
    1252: "cp1252",
    65001: "utf-8",
    936: "gbk",
    950: "big5",
    932: "shift_jis",
    949: "cp949",
}


def looks_like_mobi(data: bytes) -> bool:
    """True when the PalmDB type/creator marks a MOBI or PalmDOC file."""
    if len(data) < 78:
        return False
    return data[60:68] in (b"BOOKMOBI", b"TEXtREAd")


def _decode(data: bytes, codepage: int) -> str:
    enc = _CODEPAGES.get(codepage, "utf-8")
    try:
        return data.decode(enc)
    except UnicodeDecodeError:
        for fallback in ("utf-8", "cp1252", "gbk"):
            try:
                return data.decode(fallback)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="ignore")


def _pdb_records(data: bytes) -> list[bytes]:
    if len(data) < 78:
        raise MobiError("不是有效的 MOBI 文件（文件头不完整）")
    count = struct.unpack_from(">H", data, 76)[0]
    table_end = 78 + count * 8
    if count == 0 or table_end > len(data):
        raise MobiError("不是有效的 MOBI 文件（记录表损坏）")
    offsets = [struct.unpack_from(">L", data, 78 + i * 8)[0] for i in range(count)]
    records: list[bytes] = []
    for i, start in enumerate(offsets):
        if start > len(data):
            raise MobiError("MOBI 记录偏移越界")
        end = offsets[i + 1] if i + 1 < len(offsets) and offsets[i + 1] > start else len(data)
        records.append(data[start:end])
    return records


def palmdoc_decompress(data: bytes) -> bytes:
    """Decompress a PalmDOC LZ77 text record."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        byte = data[i]
        i += 1
        if byte == 0:
            out.append(0)
        elif byte <= 8:
            out.extend(data[i : i + byte])
            i += byte
        elif byte <= 0x7F:
            out.append(byte)
        elif byte <= 0xBF:
            if i >= n:
                break
            pair = (byte << 8) | data[i]
            i += 1
            distance = (pair >> 3) & 0x07FF
            length = (pair & 0x07) + 3
            if 0 < distance <= len(out):
                for _ in range(length):
                    out.append(out[-distance])
        else:
            out.append(0x20)
            out.append(byte ^ 0x80)
    return bytes(out)


def _trail_flags(mobi_len: int, version: int, record0: bytes) -> int:
    if mobi_len >= 0xE4 and version >= 5 and len(record0) >= 0xF4:
        return struct.unpack_from(">H", record0, 0xF2)[0]
    return 0


def _trim_trailing(data: bytes, flags: int) -> bytes:
    """Strip MOBI multibyte overlap / trailing data entries from a text record."""
    if not flags or len(data) < 4:
        return data
    trailers = 0
    bits = flags >> 1
    while bits:
        if bits & 1:
            trailers += 1
        bits >>= 1
    for _ in range(trailers):
        num = 0
        for value in data[-4:]:
            if value & 0x80:
                num = 0
            num = (num << 7) | (value & 0x7F)
        if num <= 0 or num > len(data):
            break
        data = data[:-num]
    if flags & 1 and data:
        num = (data[-1] & 0x03) + 1
        if num <= len(data):
            data = data[:-num]
    return data


def _parse_exth(record0: bytes, mobi_len: int, codepage: int) -> tuple[str, str]:
    title = ""
    author = ""
    if len(record0) < 0x84:
        return title, author
    exth_flags = struct.unpack_from(">L", record0, 0x80)[0]
    if not exth_flags & 0x40:
        return title, author
    pos = 0x10 + mobi_len
    if pos + 12 > len(record0) or record0[pos : pos + 4] != b"EXTH":
        return title, author
    count = struct.unpack_from(">L", record0, pos + 8)[0]
    pos += 12
    for _ in range(count):
        if pos + 8 > len(record0):
            break
        etype, elen = struct.unpack_from(">LL", record0, pos)
        if elen < 8 or pos + elen > len(record0):
            break
        value = record0[pos + 8 : pos + elen]
        if etype == 100 and not author:
            author = _decode(value, codepage).strip()
        elif etype == 503 and not title:
            title = _decode(value, codepage).strip()
        pos += elen
    return title, author


_BLOCK_TAGS = {
    "p", "div", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6",
    "li", "ul", "ol", "tr", "table", "section", "article", "blockquote",
    "pre", "figure", "figcaption", "header", "footer", "mbp:pagebreak",
}
_SKIP_TAGS = {"head", "style", "script", "title"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self.skip += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _SKIP_TAGS and self.skip > 0:
            self.skip -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip == 0:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    """Convert MOBI's HTML payload into readable plain text."""
    markup = markup.replace("\x00", "")
    if not re.search(r"<\s*/?\s*[a-zA-Z!]", markup):
        text = unescape(markup)
    else:
        parser = _TextExtractor()
        parser.feed(markup)
        parser.close()
        text = unescape("".join(parser.parts))
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines: list[str] = []
    for raw_line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if line:
            lines.append(line)
        elif lines and lines[-1] != "":
            lines.append("")
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines).strip()


def parse_mobi(data: bytes) -> MobiBook:
    """Parse MOBI bytes into title/author/plain text."""
    if not looks_like_mobi(data):
        raise MobiError("不是有效的 MOBI 文件（缺少 BOOKMOBI/TEXtREAd 标识）")
    records = _pdb_records(data)
    record0 = records[0]
    if len(record0) < 16:
        raise MobiError("MOBI 文件头不完整")

    compression = struct.unpack_from(">H", record0, 0)[0]
    text_length = struct.unpack_from(">L", record0, 4)[0]
    text_records = struct.unpack_from(">H", record0, 8)[0]
    crypto_type = struct.unpack_from(">H", record0, 12)[0]
    if crypto_type != 0:
        raise MobiError("该 MOBI 文件已加密（DRM），无法读取；请使用无 DRM 的版本。")

    is_mobi = record0[0x10:0x14] == b"MOBI"
    codepage = 1252
    mobi_len = 0
    version = 0
    title = ""
    author = ""
    trail_flags = 0
    if is_mobi:
        if len(record0) < 0x28:
            raise MobiError("MOBI 头部不完整")
        mobi_len = struct.unpack_from(">L", record0, 0x14)[0]
        codepage = struct.unpack_from(">L", record0, 0x1C)[0]
        version = struct.unpack_from(">L", record0, 0x24)[0]
        if len(record0) >= 0x5C:
            title_offset = struct.unpack_from(">L", record0, 0x54)[0]
            title_length = struct.unpack_from(">L", record0, 0x58)[0]
            if 0 < title_offset < len(record0) and title_length > 0:
                end = min(len(record0), title_offset + title_length)
                title = _decode(record0[title_offset:end], codepage).strip()
        exth_title, exth_author = _parse_exth(record0, mobi_len, codepage)
        title = exth_title or title
        author = exth_author
        trail_flags = _trail_flags(mobi_len, version, record0)
    else:
        raw_name = data[:32].split(b"\x00")[0]
        title = _decode(raw_name, codepage).strip()

    if compression not in (1, 2):
        if compression == 17480:
            raise MobiError("该 MOBI 使用 HUFF/CDIC 压缩，暂不支持；请用 Calibre 转成标准 MOBI/EPUB。")
        raise MobiError(f"不支持的 MOBI 压缩格式（{compression}）")

    count = text_records if 0 < text_records <= len(records) - 1 else len(records) - 1
    if count <= 0:
        raise MobiError("MOBI 中没有可读取的正文记录")
    chunks: list[bytes] = []
    for index in range(1, count + 1):
        chunk = records[index]
        if trail_flags:
            chunk = _trim_trailing(chunk, trail_flags)
        chunks.append(chunk if compression == 1 else palmdoc_decompress(chunk))
    raw_text = b"".join(chunks)
    if text_length and len(raw_text) > text_length:
        raw_text = raw_text[:text_length]

    text = html_to_text(_decode(raw_text, codepage))
    if len(text) < 50:
        raise MobiError("MOBI 正文内容过少（少于 50 字），无法编译。")
    return MobiBook(title=title, author=author, text=text)


