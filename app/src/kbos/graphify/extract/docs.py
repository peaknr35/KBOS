"""Documents (markdown, text, PDF, Word) and web pages: their sections, the files they link to, and the files and
code names they mention. Text is only scanned for links and names; none of it is followed as an instruction."""

from __future__ import annotations

import re
from pathlib import Path

from . import new_facts, node

HEADING = re.compile(r"^(#{1,2})\s+(.+?)\s*#*$", re.M)
MD_LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]+)?\]\]")
INLINE_CODE = re.compile(r"`([^`\n]{2,120})`")
BARE_PATH = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]{1,6})(?![\w/])")
FILE_EXT = re.compile(r"\.(py|pyi|ts|tsx|js|jsx|mjs|md|rst|txt|sql|sh|ps1|bat|cmd|json|ya?ml|toml|ini|html?|css|go|rs|"
                      r"java|cs|rb|php|c|h|cpp|pdf|docx|png|jpe?g|svg|gif|webp|ipynb|mp4|mp3|wav)$", re.I)
IDENT = re.compile(r"^[A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)*(?:\(\))?$")
HTML_REF = re.compile(r"""\b(?:src|href)\s*=\s*["']([^"'#?]+)""", re.I)
HTML_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
MAX_CHARS = 400_000


def _slug(s: str) -> str:
    return re.sub(r"[\s_-]+", "-", re.sub(r"[^\w\s-]", "", s.lower())).strip("-")[:60] or "section"


def _external(target: str) -> bool:
    return bool(re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I)) or target.startswith(("#", "//"))


def _mentions(facts: dict, rel: str, text: str, line_of) -> None:
    seen = set()
    for m in INLINE_CODE.finditer(text):
        val = m.group(1).strip()
        if " " not in val and ("/" in val or FILE_EXT.search(val)):
            key = ("mention_path", val.replace("\\", "/"))
        elif IDENT.match(val) and len(val) > 3:
            key = ("mention_name", val.rstrip("()"))
        else:
            continue
        if key not in seen:
            seen.add(key)
            facts["refs"].append({"kind": key[0], "src": rel, "name": key[1], "line": line_of(m.start())})
    for m in BARE_PATH.finditer(text):
        key = ("mention_path", m.group(1))
        if key not in seen:
            seen.add(key)
            facts["refs"].append({"kind": key[0], "src": rel, "name": key[1], "line": line_of(m.start())})


def _lines(text: str):
    starts = [0] + [m.end() for m in re.finditer(r"\n", text)]

    def line_of(pos: int) -> int:
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1
    return line_of


def _markdown(facts: dict, rel: str, text: str) -> None:
    line_of = _lines(text)
    first = True
    for m in HEADING.finditer(text):
        title = re.sub(r"[*_`]", "", m.group(2)).strip()
        if not title:
            continue
        if first:
            facts["summary"] = title
            first = False
        if len(m.group(1)) == 2:                                  # ## sections become nodes; # is the doc's title
            sid = f"{rel}#{_slug(title)}"
            facts["nodes"].append(node(sid, "section", title, line_of(m.start()), "markdown"))
            facts["edges"].append({"src": rel, "dst": sid, "type": "contains", "line": line_of(m.start())})
    for m in MD_LINK.finditer(text):
        target = m.group(1)
        if not _external(target):
            facts["refs"].append({"kind": "link", "src": rel, "name": target.split("#")[0], "line": line_of(m.start())})
    for m in WIKILINK.finditer(text):
        facts["refs"].append({"kind": "wikilink", "src": rel, "name": m.group(1).strip(), "line": line_of(m.start())})
    _mentions(facts, rel, text, line_of)


def extract_doc(rel: str, path: Path, kind: str) -> dict:
    facts = new_facts()
    ext = path.suffix.lower()
    if ext == ".pdf":
        from ...knowledge.chunking import read_pdf
        title, pieces = read_pdf(path, 4000)
        facts["summary"] = title
        text = "\n".join(p.text for p in pieces)[:MAX_CHARS]
        _mentions(facts, rel, text, lambda pos: 0)
        facts["doc_text"] = len(text)
        return facts
    if ext == ".docx":
        from ...knowledge.chunking import read_docx
        title, pieces = read_docx(path, 4000)
        facts["summary"] = title
        _markdown(facts, rel, "\n\n".join(p.text for p in pieces)[:MAX_CHARS])
        facts["summary"] = title
        return facts
    text = path.read_text(encoding="utf-8", errors="replace")[:MAX_CHARS]
    if kind == "web":
        line_of = _lines(text)
        t = HTML_TITLE.search(text)
        if t:
            facts["summary"] = re.sub(r"\s+", " ", t.group(1)).strip()
        for m in HTML_REF.finditer(text):
            if not _external(m.group(1)):
                facts["refs"].append({"kind": "link", "src": rel, "name": m.group(1), "line": line_of(m.start())})
        return facts
    _markdown(facts, rel, text)
    return facts
