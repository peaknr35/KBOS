"""One extractor per kind of file. Each reads ONE file and returns its facts as plain dicts (so they can be cached by
the file's hash): nodes it defines, edges it can settle by itself, and refs (names it uses) that resolve.py turns
into edges once every file is known. All local: no network, no model."""

from __future__ import annotations

import re
from pathlib import Path

# SQL inside code strings or .sql files: which tables a statement reads or writes
SQL_USE = re.compile(r"\b(?P<verb>FROM|JOIN|INTO|UPDATE|DELETE\s+FROM|TABLE(?:\s+IF\s+(?:NOT\s+)?EXISTS)?)\s+"
                     r"[`\"\[]?(?P<name>[A-Za-z_][\w]*)", re.I)
SQL_HINT = re.compile(r"^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|WITH|REPLACE)\b[\s\S]*\b(FROM|INTO|TABLE|SET|JOIN)\b", re.I)
SQL_SKIP = {"select", "where", "values", "set", "the", "a", "an", "and", "or", "not", "exists", "if", "only", "lateral"}


def new_facts() -> dict:
    return {"nodes": [], "edges": [], "refs": [], "note": ""}


def node(id: str, kind: str, label: str, line: int = 0, lang: str = "", summary: str = "") -> dict:
    return {"id": id, "kind": kind, "label": label, "line": line, "lang": lang, "summary": summary[:160]}


def sql_uses(text: str) -> list[tuple[str, str]]:
    """(table, 'reads'|'writes') for each table a piece of SQL touches."""
    out = []
    for m in SQL_USE.finditer(text):
        name, verb = m.group("name"), m.group("verb").upper()
        if name.lower() in SQL_SKIP:
            continue
        out.append((name.lower(), "writes" if verb.startswith(("INTO", "UPDATE", "DELETE")) else "reads"))
    return out


def extract(rel: str, path: Path, kind: str, lang: str) -> dict:
    """Facts for one file. Never raises: a file that can't be parsed gets a note (shown in the report)."""
    try:
        if kind == "python":
            from .python import extract_python
            return extract_python(rel, path.read_text(encoding="utf-8", errors="replace"))
        if kind == "notebook":
            from .python import extract_notebook
            return extract_notebook(rel, path)
        if kind == "code":
            from .treesitter import extract_code
            text = path.read_text(encoding="utf-8", errors="replace")
            if ".min." in rel or len(text) > 20_000 and max(map(len, text.splitlines() or [""])) > 3000:
                f = new_facts()
                f["note"] = "minified or bundled — kept as a file node"
                return f
            return extract_code(rel, text, lang)
        if kind == "sql":
            from .sql import extract_sql
            return extract_sql(rel, path.read_text(encoding="utf-8", errors="replace"))
        if kind == "shell":
            from .shell import extract_shell
            return extract_shell(rel, path.read_text(encoding="utf-8", errors="replace"), lang)
        if kind in ("doc", "web"):
            from .docs import extract_doc
            return extract_doc(rel, path, kind)
    except Exception as e:                                   # noqa: BLE001 — one bad file never stops a build
        f = new_facts()
        f["note"] = f"not parsed: {type(e).__name__}: {str(e)[:120]}"
        return f
    return new_facts()                                       # config, image, media: the file node is enough
