"""graphify: point KBOS at a project folder, get a queryable knowledge graph of it. See graphify/CONTEXT.md.

    build(folder) → data/graphs/<name>/{graph.json, GRAPH_REPORT.md, graph.html} (+ a copy in <folder>/graphify-out/)

Local and exact by default (parsers, no network, no model); `infer=True` adds a capped, cached model layer whose
edges are labelled INFERRED. Only files whose content changed since the last build are parsed again."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from .model import EXTRACTED, Edge, Graph, Node
from .walk import MAX_PARSE_BYTES, OUT_DIR, lang_of, walk

CACHE_VERSION = 1
INDEX = "index.json"
ORIGINAL = re.compile(r"^Original: `(.+?)`\s*$", re.M)


def graph_name(folder: Path) -> str:
    from ..wiki import slugify
    return slugify(Path(folder).resolve().name) or "graph"


def graphs_dir(settings) -> Path:
    return settings.data_dir / "graphs"


def _sha(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _cache_version() -> str:
    """Changes whenever an extractor changes, so cached facts from older parsers are never reused."""
    h = hashlib.sha1(str(CACHE_VERSION).encode())
    for f in sorted((Path(__file__).parent / "extract").glob("*.py")):
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def _load_cache(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw.get("files", {}) if raw.get("version") == _cache_version() else {}
    except (OSError, ValueError):
        return {}


def _wiki_pages(g: Graph, root: Path, wiki_dir: Path | None) -> int:
    """KBOS wiki source pages compiled from files in this folder → `documents` edges (page → file)."""
    if not wiki_dir or not (wiki_dir / "sources").is_dir():
        return 0
    root_low = str(root).lower().replace("\\", "/").rstrip("/") + "/"
    n = 0
    for page in (wiki_dir / "sources").glob("*.md"):
        try:                                       # only the head (title) and tail ("Original: `path`"): thousands of pages
            with open(page, "rb") as fh:
                head = fh.read(1024)
                fh.seek(max(0, page.stat().st_size - 1024))
                text = (head + b"\n" + fh.read()).decode("utf-8", errors="replace")
        except OSError:
            continue
        m = ORIGINAL.search(text)
        if not m:
            continue
        loc = m.group(1).replace("\\", "/")
        if not loc.lower().startswith(root_low):
            continue
        rel = loc[len(root_low):]
        if rel not in g.nodes:
            continue
        t = re.search(r"^title:\s*\"?(.+?)\"?\s*$", text, re.M)
        wid = f"wiki:{page.stem}"
        g.add_node(Node(wid, "wiki_page", t.group(1) if t else page.stem, file=f"wiki/sources/{page.name}"))
        g.add_edge(Edge(wid, rel, "documents", EXTRACTED, 1.0, f"wiki/sources/{page.name}"))
        n += 1
    return n


def build(folder: str | Path, settings=None, *, name: str | None = None, out_dir: Path | None = None,
          project_copy: bool = True, exclude: list[str] | None = None, infer: bool = False, max_cost: float = 1.0,
          svc=None, progress=None) -> dict:
    """Build or update the graph of `folder`. Returns paths, counts and timings. progress(done, total, current)."""
    from .analyze import analyze
    from .extract import extract
    from .report import write_report
    from .resolve import assemble

    t0 = time.time()
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)
    name = name or graph_name(root)
    if out_dir is None:
        if settings is None:
            from ..config import get_settings
            settings = get_settings()
        out_dir = graphs_dir(settings) / name
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    private = set()
    wiki_dir = None
    if settings is not None:
        private = {str(settings.data_dir.resolve()), str(settings.wiki_dir.resolve())}
        wiki_dir = settings.wiki_dir

    entries = walk(root, set(exclude or ()), private)
    cache = _load_cache(out_dir / "cache.json")
    new_cache: dict[str, dict] = {}
    facts: dict[str, dict] = {}
    files, notes = [], {}
    parsed = 0
    for i, (rel, path, kind) in enumerate(entries):
        lang = lang_of(path)
        try:
            size = path.stat().st_size
        except OSError:
            continue
        files.append({"rel": rel, "kind": kind, "lang": lang, "size": size})
        if kind in ("config", "image", "media"):
            continue
        if size > MAX_PARSE_BYTES and kind not in ("doc",):
            notes[rel] = f"too big to parse ({size // 1024} KB) — kept as a file node"
            continue
        sha = _sha(path)
        hit = cache.get(rel)
        if hit and hit.get("sha") == sha:
            fact = hit["facts"]
        else:
            if progress:
                progress(i, len(entries), rel)
            fact = extract(rel, path, kind, lang)
            parsed += 1
        new_cache[rel] = {"sha": sha, "facts": fact}
        facts[rel] = fact
        if fact.get("note"):
            notes[rel] = fact["note"]

    g = Graph(name, str(root))
    resolved = assemble(g, files, facts)
    wiki_n = _wiki_pages(g, root, wiki_dir)
    infer_stats = {}
    if infer:
        from .infer import infer_layer
        infer_stats = infer_layer(g, root, files, new_cache, out_dir, svc=svc, max_cost=max_cost, progress=progress)
    found = analyze(g)
    seconds = time.time() - t0
    stats = {"files": len(files), "parsed": parsed, "cached": len(facts) - parsed, "seconds": seconds,
             "notes": notes, "unresolved": resolved["unresolved"], "wiki_pages": wiki_n,
             "inferred_by_model": bool(infer_stats.get("edges")), "infer": infer_stats}
    g.meta = {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "stats": {k: v for k, v in stats.items() if k != "notes"},
              "communities": [{k: v for k, v in c.items()} for c in found["communities"]]}

    (out_dir / "cache.json").write_text(json.dumps({"version": _cache_version(), "files": new_cache}), encoding="utf-8")
    g.save(out_dir / "graph.json")
    report = write_report(g, found, stats)
    (out_dir / "GRAPH_REPORT.md").write_text(report, encoding="utf-8")
    from .html import write_html
    write_html(g, out_dir / "graph.html")
    _register(out_dir.parent, name, root, g)

    copy = None
    if project_copy:
        copy = root / OUT_DIR
        try:
            copy.mkdir(exist_ok=True)
            for f in ("graph.json", "GRAPH_REPORT.md", "graph.html"):
                shutil.copy2(out_dir / f, copy / f)
        except OSError as e:
            copy = None
            notes["(copy)"] = f"could not write {root / OUT_DIR}: {e}"
    return {"name": name, "root": str(root), "out": str(out_dir), "copy": str(copy) if copy else None,
            "nodes": len(g.nodes), "edges": len(g.edges), "communities": len(found["communities"]),
            "extracted": sum(e.provenance == EXTRACTED for e in g.edges), **stats, "report": report}


def _register(base: Path, name: str, root: Path, g: Graph) -> None:
    path = base / INDEX
    try:
        idx = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        idx = {}
    idx[name] = {"root": str(root), "built_at": g.meta.get("built_at"), "nodes": len(g.nodes), "edges": len(g.edges)}
    path.write_text(json.dumps(idx, indent=1), encoding="utf-8")


def list_graphs(settings) -> dict:
    try:
        return json.loads((graphs_dir(settings) / INDEX).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def find_graph(settings, ref: str | None = None, cwd: Path | None = None) -> Path:
    """graph.json for a name, a folder, or a graph.json path; default: the graph of the folder you're in (or one
    above it), else the most recently built."""
    if ref:
        p = Path(ref).expanduser()
        if p.is_file():
            return p
        if p.is_dir():
            if (p / "graph.json").exists():
                return p / "graph.json"
            if (p / OUT_DIR / "graph.json").exists():
                return p / OUT_DIR / "graph.json"
            ref = graph_name(p)
        g = graphs_dir(settings) / ref / "graph.json"
        if g.exists():
            return g
        raise FileNotFoundError(f"no graph named {ref!r} — build one with: kbos graphify <folder>")
    idx = list_graphs(settings)
    here = str((cwd or Path.cwd()).resolve()).lower()
    best = None
    for n, info in idx.items():
        r = info.get("root", "").lower()
        if here == r or here.startswith(r.rstrip("\\/") + ("\\" if "\\" in r else "/")):
            if not best or len(r) > len(idx[best]["root"]):
                best = n
    if not best and idx:
        best = max(idx, key=lambda n: idx[n].get("built_at") or "")
    if not best:
        raise FileNotFoundError("no graphs yet — build one with: kbos graphify <folder>")
    return graphs_dir(settings) / best / "graph.json"
