"""Turn files into (title, chunks). Markdown/Obsidian are split by headings; PDFs by page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$", re.M)


@dataclass
class Piece:
    heading: str
    text: str


def clean_markdown(text: str) -> tuple[str, dict]:
    """Strip YAML frontmatter (returned as dict of simple key: value) and resolve [[wikilinks]] to their text."""
    meta: dict = {}
    m = FRONTMATTER.match(text)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip().strip("\"'")
        text = text[m.end():]
    text = WIKILINK.sub(lambda w: w.group(2) or w.group(1), text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # drop images
    return text, meta


def split_markdown(text: str, max_chars: int) -> list[Piece]:
    """Split on headings, then pack paragraphs into chunks of ~max_chars, keeping the heading path."""
    sections: list[tuple[str, str]] = []
    path: list[str] = []
    last = 0
    current = ""
    for m in HEADING.finditer(text):
        sections.append((" > ".join(path), text[last:m.start()]))
        level, title = len(m.group(1)), m.group(2).strip()
        path = path[: level - 1] + [title]
        current = " > ".join(path)
        last = m.end()
    sections.append((current, text[last:]))

    pieces: list[Piece] = []
    for heading, body in sections:
        paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        buf = ""
        for p in paras:
            while len(p) > max_chars:  # very long paragraph: hard split
                if buf:
                    pieces.append(Piece(heading, buf)); buf = ""
                pieces.append(Piece(heading, p[:max_chars])); p = p[max_chars:]
            if len(buf) + len(p) + 2 > max_chars and buf:
                pieces.append(Piece(heading, buf)); buf = ""
            buf = f"{buf}\n\n{p}" if buf else p
        if buf:
            pieces.append(Piece(heading, buf))
    return pieces


MAX_PDF_PAGES = 2000   # past this a PDF is a scanned archive, not a document: the rest is left out


def read_pdf(path: Path, max_chars: int) -> tuple[str, list[Piece]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    title = (reader.metadata.title if reader.metadata and reader.metadata.title else path.stem).strip()
    pieces: list[Piece] = []
    for i, page in enumerate(reader.pages, start=1):
        if i > MAX_PDF_PAGES:
            pieces.append(Piece(f"page {i}", f"(only the first {MAX_PDF_PAGES} pages of this PDF were imported)"))
            break
        text = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
        for p in split_markdown(text, max_chars):
            pieces.append(Piece(f"page {i}", p.text))
    return title, pieces


def read_docx(path: Path, max_chars: int) -> tuple[str, list[Piece]]:
    """Word document → markdown (Heading styles become #, tables become rows) → heading-aware pieces."""
    from docx import Document

    doc = Document(str(path))
    lines: list[str] = []
    for block in doc.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            from docx.text.paragraph import Paragraph
            p = Paragraph(block, doc)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name if p.style is not None else "").lower()
            level = next((int(c) for c in style if c.isdigit()), 1) if style.startswith("heading") or style == "title" else 0
            lines.append(f"{'#' * min(level, 4)} {text}" if level else text)
        elif tag == "tbl":
            from docx.table import Table
            for row in Table(block, doc).rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(cells):
                    lines.append("| " + " | ".join(cells) + " |")
    text = "\n\n".join(lines)
    core = doc.core_properties
    m = re.search(r"^#+\s+(.+)$", text, re.M)
    title = (core.title or (m.group(1) if m else "") or path.stem).strip()
    return title, split_markdown(text, max_chars)


def read_markdown(path: Path, max_chars: int) -> tuple[str, list[Piece], dict]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text, meta = clean_markdown(raw)
    m = re.search(r"^#\s+(.+)$", text, re.M)
    title = meta.get("title") or (m.group(1).strip() if m else path.stem)
    return title, split_markdown(text, max_chars), meta
