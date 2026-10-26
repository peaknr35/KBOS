"""Python, with the standard library's `ast`: classes, functions, methods, imports, calls, base classes, and the
SQL tables named in string literals."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from . import SQL_HINT, new_facts, node, sql_uses


def _dotted(e: ast.expr) -> str:
    if isinstance(e, ast.Name):
        return e.id
    if isinstance(e, ast.Attribute):
        left = _dotted(e.value)
        return f"{left}.{e.attr}" if left else e.attr
    if isinstance(e, ast.Call):
        return _dotted(e.func)
    return ""


def _doc(n) -> str:
    d = ast.get_docstring(n) or ""
    return d.strip().split("\n")[0]


class _Body(ast.NodeVisitor):
    """Calls and SQL strings inside one definition (nested functions and lambdas count as the enclosing one)."""

    def __init__(self, facts: dict, src: str, line_offset: int):
        self.facts, self.src, self.off, self.seen = facts, src, line_offset, set()

    def visit_Call(self, c: ast.Call) -> None:
        full = _dotted(c.func)
        if full:
            qual, _, name = full.rpartition(".")
            key = (qual, name)
            if key not in self.seen:
                self.seen.add(key)
                self.facts["refs"].append({"kind": "call", "src": self.src, "name": name, "qual": qual,
                                           "line": c.lineno + self.off})
        self.generic_visit(c)

    def visit_Constant(self, c: ast.Constant) -> None:
        if isinstance(c.value, str) and len(c.value) > 12 and SQL_HINT.search(c.value):
            for table, mode in sql_uses(c.value):
                if (table, mode) not in self.seen:
                    self.seen.add((table, mode))
                    self.facts["refs"].append({"kind": "table", "src": self.src, "name": table, "mode": mode,
                                               "line": c.lineno + self.off})

    def visit_ClassDef(self, n):          # a class inside a function: its calls still belong to the function
        self.generic_visit(n)


def extract_python(rel: str, text: str, line_offset: int = 0) -> dict:
    facts = new_facts()
    tree = ast.parse(text)
    mod_doc = _doc(tree)
    if mod_doc:
        facts["summary"] = mod_doc
    module_level: list[ast.stmt] = []

    def define(n, qual: str, kind: str, parent: str):
        sid = f"{rel}::{qual}"
        facts["nodes"].append(node(sid, kind, qual, n.lineno + line_offset, "python", _doc(n)))
        facts["edges"].append({"src": parent, "dst": sid, "type": "defines", "line": n.lineno + line_offset})
        return sid

    for st in tree.body:
        if isinstance(st, ast.ClassDef):
            cid = define(st, st.name, "class", rel)
            for b in st.bases:
                name = _dotted(b)
                if name and name not in ("object", "Protocol", "Generic"):
                    q, _, last = name.rpartition(".")
                    facts["refs"].append({"kind": "inherit", "src": cid, "name": last, "qual": q,
                                          "line": st.lineno + line_offset})
            for m in st.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    mid = define(m, f"{st.name}.{m.name}", "method", cid)
                    _Body(facts, mid, line_offset).visit(m)
                else:
                    _Body(facts, cid, line_offset).visit(m)
        elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fid = define(st, st.name, "function", rel)
            _Body(facts, fid, line_offset).visit(st)
        elif isinstance(st, ast.Import):
            for a in st.names:
                facts["refs"].append({"kind": "import", "src": rel, "module": a.name, "level": 0, "names": [],
                                      "alias": a.asname or "", "line": st.lineno + line_offset})
        elif isinstance(st, ast.ImportFrom):
            facts["refs"].append({"kind": "import", "src": rel, "module": st.module or "", "level": st.level,
                                  "names": [[a.name, a.asname or a.name] for a in st.names], "alias": "",
                                  "line": st.lineno + line_offset})
        else:
            module_level.append(st)
    # imports inside functions (common in this codebase: lazy imports) still say what the file depends on
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n not in tree.body:
            facts["refs"].append({"kind": "import", "src": rel, "module": n.module or "", "level": n.level,
                                  "names": [[a.name, a.asname or a.name] for a in n.names], "alias": "",
                                  "line": n.lineno + line_offset})
        elif isinstance(n, ast.Import) and n not in tree.body:
            for a in n.names:
                facts["refs"].append({"kind": "import", "src": rel, "module": a.name, "level": 0, "names": [],
                                      "alias": a.asname or "", "line": n.lineno + line_offset})
    body = _Body(facts, rel, line_offset)
    for st in module_level:
        body.visit(st)
    return facts


def extract_notebook(rel: str, path: Path) -> dict:
    """A Jupyter notebook: its code cells, read as one Python file (cells that don't parse are left out)."""
    nb = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    out, line = new_facts(), 0
    for cell in nb.get("cells", []):
        src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else cell.get("source", "")
        if cell.get("cell_type") == "code":
            try:
                part = extract_python(rel, "\n".join(ln for ln in src.split("\n") if not ln.lstrip().startswith(("%", "!"))), line)
                for k in ("nodes", "edges", "refs"):
                    out[k] += part[k]
            except SyntaxError:
                pass
        line += src.count("\n") + 1
    return out
