"""Other languages (JS/TS, Go, Rust, Java, C#, Ruby, PHP, C/C++, …) through tree-sitter-language-pack: classes,
functions, methods, imports, and the names each definition calls. The grammar for a language is downloaded once
on first use and cached; without it (offline, not installed) a regex reads imports and definitions only."""

from __future__ import annotations

import re

from . import SQL_HINT, new_facts, node, sql_uses

CALL = re.compile(r"(?:\b([A-Za-z_$][\w$]*)\s*\.\s*)?\b([A-Za-z_$][\w$]*)\s*(?:<[^<>()]*>)?\s*\(")
NOT_CALLS = {"if", "for", "while", "switch", "catch", "return", "function", "typeof", "new", "await", "sizeof",
             "super", "this", "import", "require", "fn", "func", "match", "elif", "and", "or", "not", "defined"}
QUOTED = re.compile(r"""["'`]([^"'`]+)["'`]""")
USE_PATH = re.compile(r"^\s*(?:import|use|using|package|from|require|include)\s+(?:static\s+)?([\w.:\\/*]+)")
STRING = re.compile(r"""(["'`])((?:\\.|(?!\1).){12,}?)\1""", re.S)
KIND = {"Class": "class", "Struct": "class", "Interface": "class", "Trait": "class", "Enum": "class",
        "Module": "module", "Namespace": "module", "Impl": "class", "Type": "class",
        "Function": "function", "Method": "method", "Constructor": "method"}
FALLBACK_DEF = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?"
                          r"(?P<kw>function|class|interface|struct|enum|trait|def|func|fn|module|impl)\s+"
                          r"(?:\([^)]*\)\s*)?(?P<name>[A-Za-z_$][\w$]*)", re.M)
FALLBACK_IMPORT = re.compile(r"""^\s*(?:import\b[^'"\n]*|export\b[^'"\n]*from|.*\brequire\s*\(|#include)\s*["'<]([^"'>]+)""", re.M)
_unavailable: set[str] = set()


def _module_of(statement: str) -> str:
    m = QUOTED.search(statement)
    if m:
        return m.group(1)
    m = USE_PATH.match(statement)
    return m.group(1).rstrip(";").replace("::", ".") if m else ""


def _calls(facts: dict, src: str, body: str, line0: int) -> None:
    seen = set()
    for m in CALL.finditer(body):
        qual, name = m.group(1) or "", m.group(2)
        if name in NOT_CALLS or (qual, name) in seen:
            continue
        seen.add((qual, name))
        facts["refs"].append({"kind": "call", "src": src, "name": name, "qual": qual,
                              "line": line0 + body.count("\n", 0, m.start())})
    for m in STRING.finditer(body):
        if SQL_HINT.search(m.group(2)):
            for table, mode in sql_uses(m.group(2)):
                facts["refs"].append({"kind": "table", "src": src, "name": table, "mode": mode,
                                      "line": line0 + body.count("\n", 0, m.start())})


def _fallback(rel: str, text: str, lang: str, why: str) -> dict:
    facts = new_facts()
    facts["note"] = f"regex only ({why}): imports and definitions, no calls"
    for m in FALLBACK_DEF.finditer(text):
        kind = "function" if m.group("kw") in ("function", "def", "func", "fn") else "class"
        line = text.count("\n", 0, m.start()) + 1
        sid = f"{rel}::{m.group('name')}"
        facts["nodes"].append(node(sid, kind, m.group("name"), line, lang))
        facts["edges"].append({"src": rel, "dst": sid, "type": "defines", "line": line})
    for m in FALLBACK_IMPORT.finditer(text):
        facts["refs"].append({"kind": "import_path", "src": rel, "name": m.group(1), "names": [],
                              "line": text.count("\n", 0, m.start()) + 1})
    return facts


def extract_code(rel: str, text: str, lang: str) -> dict:
    if lang in _unavailable:
        return _fallback(rel, text, lang, f"no {lang} grammar")
    try:
        import tree_sitter_language_pack as tslp
        result = tslp.process(text, tslp.ProcessConfig(language=lang, structure=True, imports=True))
    except Exception as e:                                       # noqa: BLE001 — not installed / offline / no grammar
        _unavailable.add(lang)
        return _fallback(rel, text, lang, f"no {lang} grammar: {type(e).__name__}")
    facts = new_facts()
    data = text.encode("utf-8")

    def body_of(span) -> str:
        return data[span.start_byte:span.end_byte].decode("utf-8", errors="replace")

    covered: list[tuple[int, int]] = []

    def walk(items, parent: str, prefix: str) -> None:
        for it in items:
            kind = KIND.get(str(getattr(it.kind, "name", it.kind)).split(".")[-1])
            if not kind or not it.name:
                continue
            if kind == "function" and prefix:
                kind = "method"
            qual = f"{prefix}.{it.name}" if prefix else it.name
            sid = f"{rel}::{qual}"
            line = it.span.start_line + 1
            facts["nodes"].append(node(sid, kind, qual, line, lang, (it.doc_comment or "").strip().split("\n")[0]))
            facts["edges"].append({"src": parent, "dst": sid, "type": "defines", "line": line})
            if it.children:
                walk(it.children, sid, qual if kind in ("class", "module") else prefix)
            if kind in ("function", "method"):
                covered.append((it.span.start_byte, it.span.end_byte))
                _calls(facts, sid, body_of(it.span), line)

    walk(result.structure, rel, "")
    for imp in result.imports:
        target = _module_of(imp.source)
        if target:
            facts["refs"].append({"kind": "import_path", "src": rel, "name": target, "names": list(imp.items or []),
                                  "line": imp.span.start_line + 1})
    # code outside any function (top-level scripts, JSX modules) calls things too
    rest, pos = [], 0
    for a, b in sorted(covered):
        if a > pos:
            rest.append(data[pos:a].decode("utf-8", errors="replace"))
        pos = max(pos, b)
    rest.append(data[pos:].decode("utf-8", errors="replace"))
    top = "\n".join(rest)
    if top.strip():
        _calls(facts, rel, top, 0)
        for r in facts["refs"]:
            if r["src"] == rel and r["kind"] in ("call", "table"):
                r["line"] = 0                                     # positions in the joined text aren't real lines
    return facts
