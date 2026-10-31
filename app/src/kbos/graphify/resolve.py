"""Turn every file's facts into one graph: folder/file nodes, the nodes each file defined, and edges for the names
files use (imports, calls, base classes, tables, scripts run, links, mentions).

Provenance rule: an edge is EXTRACTED when the file itself settles it (an import that resolves to a project file, a
call to a name the file defines or imported, a link to a path that exists). A call or mention matched only by name
somewhere else in the project is INFERRED, with a confidence, and only when the name is unambiguous."""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import unquote

from .model import EXTRACTED, INFERRED, Edge, Graph, Node

FILE_KIND = {"python": "file", "code": "file", "notebook": "file", "sql": "file", "shell": "script", "doc": "doc",
             "web": "file", "config": "file", "image": "image", "media": "media"}
SELF = {"self", "this", "cls", "Self", "@"}
COMMON = {"get", "set", "run", "main", "init", "__init__", "update", "load", "save", "close", "open", "read",
          "write", "add", "remove", "delete", "start", "stop", "call", "apply", "format", "join", "split", "append",
          "push", "map", "filter", "render", "log", "print", "len", "str", "int", "dict", "list", "test", "setup",
          "then", "catch", "emit", "send", "parse", "build", "create", "find", "keys", "values", "items", "copy",
          "sort", "next", "error", "info", "warn", "debug", "value", "data", "name", "type", "id", "text", "json",
          "to_dict", "from_dict", "__call__", "__enter__", "__exit__", "handle", "process", "execute", "reset",
          "clear", "check", "validate", "fetch", "post", "put", "patch", "use", "on", "off", "toString", "length"}
STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
JS_EXT = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".d.ts", "/index.ts", "/index.tsx", "/index.js", "/index.jsx",
          ".vue", ".svelte", ".css", ".json")


def _parent(rel: str) -> str:
    p = str(PurePosixPath(rel).parent)
    return "" if p == "." else p


def _norm(path: str) -> str:
    parts: list[str] = []
    for part in path.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts)


class Resolver:
    def __init__(self, g: Graph, files: list[dict], facts: dict[str, dict]):
        self.g, self.files, self.facts = g, files, facts
        self.rels = {f["rel"] for f in files}
        self.folders: set[str] = set()
        self.by_base: dict[str, list[str]] = defaultdict(list)       # file name → rels
        self.by_stem: dict[str, list[str]] = defaultdict(list)       # lower stem → rels (wikilinks, includes)
        self.py_mod: dict[str, list[str]] = defaultdict(list)        # dotted suffix → .py rels
        self.by_name: dict[str, list[str]] = defaultdict(list)       # symbol short name → ids
        self.by_qual: dict[str, list[str]] = defaultdict(list)       # Class.method → ids
        self.tables: dict[str, str] = {}
        self.alias: dict[str, dict[str, tuple[str, str]]] = defaultdict(dict)   # rel → name → ("file"|"sym", id)
        self.imports_of: dict[str, set[str]] = defaultdict(set)
        self.unresolved = 0

    # ------------------------------------------------------------------ nodes
    def add_nodes(self) -> None:
        g = self.g
        g.add_node(Node("/", "folder", PurePosixPath(g.root).name or g.root))
        for f in self.files:
            rel = f["rel"]
            parts = rel.split("/")
            for i in range(1, len(parts)):
                d = "/".join(parts[:i])
                if d not in self.folders:
                    self.folders.add(d)
                    g.add_node(Node(d + "/", "folder", parts[i - 1], file=d))
                    self._edge(("/".join(parts[:i - 1]) + "/") if i > 1 else "/", d + "/", "contains", "", 0)
            fact = self.facts.get(rel) or {}
            g.add_node(Node(rel, FILE_KIND.get(f["kind"], "file"), parts[-1], file=rel, lang=f["lang"],
                            summary=(fact.get("summary") or "")[:160]))
            self._edge((_parent(rel) + "/") if "/" in rel else "/", rel, "contains", "", 0)
            self.by_base[parts[-1].lower()].append(rel)
            self.by_stem[PurePosixPath(parts[-1]).stem.lower()].append(rel)
            if rel.endswith((".py", ".pyi")):
                mod = rel.rsplit(".", 1)[0].split("/")
                if mod[-1] == "__init__":
                    mod = mod[:-1]
                for i in range(len(mod)):
                    self.py_mod[".".join(mod[i:])].append(rel)
        for rel, fact in self.facts.items():
            for n in fact.get("nodes", []):
                node = g.add_node(Node(n["id"], n["kind"], n["label"], file=rel if not n["id"].startswith("table:") else rel,
                                       line=n.get("line", 0), lang=n.get("lang", ""), summary=n.get("summary", "")))
                if n["kind"] in ("table", "view"):
                    self.tables[n["label"].lower()] = node.id
                elif "::" in n["id"]:
                    qual = n["id"].split("::", 1)[1]
                    self.by_name[qual.rsplit(".", 1)[-1]].append(n["id"])
                    self.by_qual[qual].append(n["id"])
            for e in fact.get("edges", []):
                self._edge(e["src"], e["dst"], e["type"], rel, e.get("line", 0))

    def _edge(self, src: str, dst: str, type_: str, rel: str, line: int, prov: str = EXTRACTED, conf: float = 1.0) -> None:
        ev = f"{rel}:{line}" if rel and line else rel
        self.g.add_edge(Edge(src, dst, type_, prov, round(conf, 2), ev))

    # ------------------------------------------------------------------ edges
    def resolve(self) -> None:
        refs = [(rel, r) for rel, fact in self.facts.items() for r in fact.get("refs", [])]
        for rel, r in refs:                                     # imports first: calls use the aliases they set
            if r["kind"] == "import":
                self._py_import(rel, r)
            elif r["kind"] == "import_path":
                self._path_import(rel, r)
        for rel, r in refs:
            k = r["kind"]
            if k in ("call", "inherit"):
                self._call(rel, r, "calls" if k == "call" else "inherits")
            elif k == "table":
                self._table(rel, r)
            elif k in ("run", "command"):
                self._run(rel, r)
            elif k in ("link", "wikilink"):
                self._link(rel, r)
            elif k in ("mention_path", "mention_name"):
                self._mention(rel, r)

    def _package(self, name: str) -> str | None:
        top = "/".join(name.split("/")[:2]) if name.startswith("@") else name.split("/")[0].split(".")[0]
        if top in STDLIB or top.startswith("node:"):
            return None                                     # the standard library would be every file's hub
        pid = f"pkg:{top}"
        self.g.add_node(Node(pid, "package", top))
        return pid

    def _pkg_edge(self, rel: str, name: str, line: int) -> None:
        pid = self._package(name)
        if pid:
            self._edge(rel, pid, "imports", rel, line)

    def _py_target(self, rel: str, module: str, level: int) -> str | None:
        if level:
            base = rel.split("/")[:-1]
            if level > 1:
                base = base[: len(base) - (level - 1)]
            parts = base + (module.split(".") if module else [])
            for cand in ("/".join(parts) + ".py", "/".join(parts) + "/__init__.py"):
                if cand in self.rels:
                    return cand
            return None
        cands = self.py_mod.get(module, [])
        if len(cands) == 1:
            return cands[0]
        if cands:                                               # several: the one nearest the importing file
            return max(cands, key=lambda c: (len(_common(c, rel)), -len(c)))
        return None

    def _py_import(self, rel: str, r: dict) -> None:
        target = self._py_target(rel, r["module"], r["level"])
        if r["names"]:
            for name, alias in r["names"]:
                sub = self._py_target(rel, f"{r['module']}.{name}" if r["module"] else name, r["level"])
                if sub:
                    self.alias[rel][alias] = ("file", sub)
                    self._import_edge(rel, sub, r["line"])
                elif target:
                    sid = f"{target}::{name}"
                    if sid in self.g.nodes:
                        self.alias[rel][alias] = ("sym", sid)
                    self._import_edge(rel, target, r["line"])
                elif not r["level"]:
                    self._pkg_edge(rel, r["module"], r["line"])
            return
        if target:
            self.alias[rel][r["alias"] or r["module"]] = ("file", target)
            self._import_edge(rel, target, r["line"])
        elif not r["level"] and r["module"]:
            self._pkg_edge(rel, r["module"], r["line"])

    def _import_edge(self, rel: str, target: str, line: int) -> None:
        self.imports_of[rel].add(target)
        self._edge(rel, target, "imports", rel, line)

    def _path_import(self, rel: str, r: dict) -> None:
        name = r["name"]
        target = None
        if name.startswith((".", "/")):
            base = _norm(f"{_parent(rel)}/{name}") if name.startswith(".") else _norm(name)
            target = next((base + ext for ext in JS_EXT if base + ext in self.rels), None)
        elif name.startswith(("@/", "~/")):                    # path alias: the nearest enclosing project's src/
            parts = rel.split("/")[:-1]
            for i in range(len(parts), -1, -1):
                anc = "/".join(parts[:i])
                for base in (_norm(f"{anc}/src/{name[2:]}"), _norm(f"{anc}/app/{name[2:]}"), _norm(f"{anc}/{name[2:]}")):
                    target = next((base + ext for ext in JS_EXT if base + ext in self.rels), None)
                    if target:
                        break
                if target:
                    break
        else:
            cands = self.by_base.get(name.split("/")[-1].lower(), []) if "." in name.split("/")[-1] else []
            if len(cands) == 1:
                target = cands[0]                             # C/C++ "#include "x.h"" and the like
            elif "." in name or "::" in name or "/" in name:      # a bare word ("http", "react") is a package
                tail = name.replace(".", "/").replace("::", "/")
                hits = [x for x in self.rels if x.rsplit(".", 1)[0].endswith("/" + tail) or x.rsplit(".", 1)[0] == tail]
                if len(hits) == 1:
                    target = hits[0]                            # Java / Go / Rust style module paths
        if target:
            self._import_edge(rel, target, r["line"])
            for item in r.get("names") or []:
                sid = f"{target}::{item}"
                if sid in self.g.nodes:
                    self.alias[rel][item] = ("sym", sid)
            stem = PurePosixPath(target).stem
            self.alias[rel].setdefault(stem, ("file", target))
        elif not name.startswith((".", "/", "@/", "~/")):
            self._pkg_edge(rel, name, r["line"])
        else:
            self.unresolved += 1

    def _symbol(self, rel: str, src: str, name: str, qual: str) -> tuple[str, str, float] | None:
        """(target id, provenance, confidence) for a name used in rel, or None."""
        nodes = self.g.nodes
        if qual in SELF and "::" in src:
            cls = src.split("::", 1)[1].rsplit(".", 1)[0]
            sid = f"{rel}::{cls}.{name}"
            if sid in nodes:
                return sid, EXTRACTED, 1.0
        al = self.alias.get(rel, {})
        if not qual and name in al and al[name][0] == "sym":
            return al[name][1], EXTRACTED, 1.0
        if qual and qual in al and al[qual][0] == "file":
            sid = f"{al[qual][1]}::{name}"
            if sid in nodes:
                return sid, EXTRACTED, 1.0
        if not qual and f"{rel}::{name}" in nodes:
            return f"{rel}::{name}", EXTRACTED, 1.0
        if qual and f"{rel}::{qual}.{name}" in nodes:
            return f"{rel}::{qual}.{name}", EXTRACTED, 1.0
        if name in COMMON or len(name) < 3:
            return None
        cands = [c for c in self.by_name.get(name, []) if c != src]
        if len(cands) == 1:
            return cands[0], INFERRED, 0.5 if qual else 0.6
        near = [c for c in cands if c.split("::", 1)[0] in self.imports_of.get(rel, ())]
        if len(near) == 1:
            return near[0], INFERRED, 0.7
        return None

    def _call(self, rel: str, r: dict, type_: str) -> None:
        hit = self._symbol(rel, r["src"], r["name"], r.get("qual", ""))
        if hit:
            self._edge(r["src"], hit[0], type_, rel, r["line"], hit[1], hit[2])

    def _table(self, rel: str, r: dict) -> None:
        tid = self.tables.get(r["name"])
        if not tid:
            return
        mode = r["mode"]
        type_ = {"reads": "reads_table", "writes": "writes_table"}.get(mode, "references_table")
        from_sql = rel.endswith(".sql")
        if from_sql and type_ != "references_table":
            type_ = "references_table"
        self._edge(r["src"], tid, type_, rel, r["line"], EXTRACTED if from_sql else INFERRED, 1.0 if from_sql else 0.8)

    def _file_for(self, rel: str, path: str) -> str | None:
        path = unquote(path.replace("\\", "/")).split("?")[0]
        for cand in (_norm(f"{_parent(rel)}/{path}"), _norm(path)):
            if cand in self.rels:
                return cand
            if cand.rstrip("/") in self.folders:
                return cand.rstrip("/") + "/"
        base = path.rsplit("/", 1)[-1].lower()
        cands = self.by_base.get(base, [])
        if len(cands) == 1 and "/" not in path.strip("./"):
            return cands[0]
        hits = [x for x in cands if x.endswith("/" + path.lstrip("./")) or x == path.lstrip("./")]
        return hits[0] if len(hits) == 1 else None

    def _run(self, rel: str, r: dict) -> None:
        if r["kind"] == "run":
            target = self._file_for(rel, r["name"])
            if target:
                self._edge(rel, target, "runs", rel, r["line"])
            return
        cid = f"cmd:{r['name']}"
        self.g.add_node(Node(cid, "command", r["name"]))
        self._edge(rel, cid, "runs", rel, r["line"])

    def _link(self, rel: str, r: dict) -> None:
        if r["kind"] == "wikilink":
            from ..wiki import slugify
            cands = self.by_stem.get(r["name"].lower(), []) or self.by_stem.get(slugify(r["name"]), [])
            target = cands[0] if len(cands) == 1 else None
        else:
            target = self._file_for(rel, r["name"]) if r["name"] else None
        if target:
            self._edge(rel, target, "links_to", rel, r["line"])
        else:
            self.unresolved += 1

    def _mention(self, rel: str, r: dict) -> None:
        if r["kind"] == "mention_path":
            target = self._file_for(rel, r["name"])
            if target and target != rel:
                self._edge(rel, target, "mentions", rel, r["line"])
            return
        name = r["name"]
        cands = self.by_qual.get(name, []) if "." in name else self.by_name.get(name, [])
        if "." in name and not cands:
            cands = self.by_name.get(name.rsplit(".", 1)[-1], [])
        if len(cands) == 1 and name not in COMMON:
            self._edge(rel, cands[0], "mentions", rel, r["line"], INFERRED, 0.6)


def _common(a: str, b: str) -> list[str]:
    out = []
    for x, y in zip(a.split("/"), b.split("/"), strict=False):
        if x != y:
            break
        out.append(x)
    return out


def assemble(g: Graph, files: list[dict], facts: dict[str, dict]) -> dict:
    r = Resolver(g, files, facts)
    r.add_nodes()
    r.resolve()
    return {"unresolved": r.unresolved}
