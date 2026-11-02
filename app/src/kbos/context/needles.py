"""Needles: the lines a summary must never paraphrase (M67). Ids and hashes, file paths, long numbers (ports, versions,
amounts), and hard constraints ("never", "must not", "only") that carry one of those. Deterministic, no model call;
it finds the usual suspects, not every important line, so the full text stays one re-fetch away (pack.py's file index)."""

from __future__ import annotations

import re

HEX = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,}\b", re.I)          # 8+ hex chars, digits and letters
# a path: rooted (/x, ~/x, C:\x, ./x), or with a file extension, or three or more segments; "and/or" is not one
PATH = re.compile(r"(?<![\w.])(?:(?:[A-Za-z]:|~|\.{1,2})?[/\\][\w.\-]+(?:[/\\][\w.\-]+)*"
                  r"|[\w.\-]+(?:[/\\][\w.\-]+)+\.[A-Za-z0-9]{1,8}\b"
                  r"|[\w.\-]+(?:[/\\][\w.\-]+){2,})")
NUMBER = re.compile(r"(?<![\w.])\d[\d,._]{3,}\d?(?![\w])")                               # 4+ digits
NEGATION = re.compile(r"\b(never|must not|mustn't|do not|don't|cannot|can't|only|no more than|at most|forbidden)\b", re.I)
URL = re.compile(r"https?://\S+")


def kinds(line: str) -> set[str]:
    """Which load-bearing tokens a line carries."""
    bare = URL.sub(" ", line)
    found = set()
    if HEX.search(bare):
        found.add("id")
    if PATH.search(bare):
        found.add("path")
    if any(len(re.sub(r"\D", "", n)) >= 4 for n in NUMBER.findall(bare)):
        found.add("number")
    if URL.search(line):
        found.add("path")
    return found


def extract(text: str, cap: int = 40) -> list[str]:
    """Verbatim lines worth keeping word for word, in order, deduplicated. A negation only counts with a token beside it:
    "never push to 192.168.1.1:8080" is a needle, "never give up" is not."""
    out, seen = [], set()
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("-*• ").strip()
        if not line or len(line) > 400 or line in seen:
            continue
        k = kinds(line)
        if k and (NEGATION.search(line) or k & {"id", "path", "number"}):
            out.append(line)
            seen.add(line)
            if len(out) >= cap:
                break
    return out
