"""SQL files: tables and views they create, foreign keys between tables, and the tables other statements use."""

from __future__ import annotations

import re

from . import new_facts, node, sql_uses

CREATE = re.compile(r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP(?:ORARY)?\s+|VIRTUAL\s+)?(?P<kind>TABLE|VIEW)\s+"
                    r"(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(?:\w+\.)?(?P<name>[A-Za-z_]\w*)", re.I)
REFERENCES = re.compile(r"\bREFERENCES\s+[`\"\[]?(?:\w+\.)?(?P<name>[A-Za-z_]\w*)", re.I)
COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def extract_sql(rel: str, text: str) -> dict:
    facts = new_facts()
    clean = COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)       # keep offsets → line numbers
    statements, start = [], 0
    for m in re.finditer(r";", clean):
        statements.append((start, clean[start:m.end()]))
        start = m.end()
    statements.append((start, clean[start:]))
    seen = set()
    for pos, st in statements:
        if not st.strip():
            continue
        line = _line(clean, pos + len(st) - len(st.lstrip()))
        c = CREATE.search(st)
        if c:
            name, kind = c.group("name").lower(), c.group("kind").lower()
            tid = f"table:{name}"
            facts["nodes"].append(node(tid, "view" if kind == "view" else "table", name, line, "sql"))
            facts["edges"].append({"src": rel, "dst": tid, "type": "defines_table", "line": line})
            for r in REFERENCES.finditer(st):
                facts["refs"].append({"kind": "table", "src": tid, "name": r.group("name").lower(), "mode": "references",
                                      "line": _line(clean, pos + r.start())})
            if kind == "view":
                for table, _ in sql_uses(st[c.end():]):
                    facts["refs"].append({"kind": "table", "src": tid, "name": table, "mode": "references", "line": line})
            continue
        for table, mode in sql_uses(st):
            if (table, mode) not in seen:
                seen.add((table, mode))
                facts["refs"].append({"kind": "table", "src": rel, "name": table, "mode": mode, "line": line})
    return facts
