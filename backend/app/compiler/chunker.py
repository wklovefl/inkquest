from __future__ import annotations

import re

CHAPTER_RE = re.compile(
    r"^\s*(第[一二三四五六七八九十百零〇\d]{1,4}[章回节幕]|Chapter\s+\d+)[^\n]{0,40}$",
    re.MULTILINE,
)


def split_chapters(text: str) -> list[tuple[str, str]]:
    """Split by Chinese/English chapter headings; fall back to one chapter."""
    matches = list(CHAPTER_RE.finditer(text))
    if not matches:
        return [("全文", text.strip())]
    chapters: list[tuple[str, str]] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            chapters.append((m.group(0).strip(), body))
    return chapters or [("全文", text.strip())]


def chunk_text(text: str, size: int = 2500, overlap: int = 150) -> list[str]:
    """Paragraph-aware chunking with overlap so facts are not cut mid-sentence."""
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[end - min(200, end - start): end]
            cut = max(window.rfind("。"), window.rfind("\n"), window.rfind("！"), window.rfind("？"))
            if cut > 0:
                end = end - min(200, end - start) + cut + 1
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(0, end - overlap)
    return chunks
