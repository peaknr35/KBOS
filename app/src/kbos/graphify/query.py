"""Ask a built graph: explain one thing, find the path between two, or pull the subgraph a question is about.
Every answer is a list of edges with their type, provenance and the file:line they came from."""

from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .model import EXTRACTED, Edge, Graph

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "was", "how", "what", "which",
        "where", "who", "why", "does", "do", "did", "this", "that", "these", "those", "with", "from", "into", "it",
        "its", "be", "by", "at", "as", "can", "my", "our", "your", "about", "between", "connect", "connected",
        "work", "works", "use", "uses", "used", "there", "any", "all", "get", "gets", "when", "then", "than",
        "show", "me", "tell", "explain", "find", "code", "file", "files", "project", "thing", "things"}
COST = {"contains": 3.0, "mentions": 2.0, "related_to": 2.0}


@lru_cache(maxsize=8)
def _load(path: str, mtime: float) -> Graph:
    return Graph.load(Path(path))


def load(path: Path) -> Graph:
    p = Path(path)
    return _load(str(p), p.stat().st_mtime)


class Index:
    def __init__(self, g: Graph):
        self.g = g
        self.out: dict[str, list[Edge]] = defaultdict(list)
        self.inc: dict[str, list[Edge]] = defaultdict(list)
        for e in g.edges:
            self.out[e.src].append(e)
            self.inc[e.dst].append(e)

    def find(self, term: str, limit: int = 5) -> list[str]:
        """Node ids that best match a name, path or id."""
        t = term.strip().strip("`\"'").rstrip("()")
        low = t.lower()
        scored = []
        for nid, n in self.g.nodes.items():
            label, file = n.label.lower(), n.file.lower()
            if nid.lower() == low:
                s = 100
            elif ":" in nid and nid.split(":", 1)[1].lower() == low:
                s = 95  # concept:sleep-consolidation, table:users → the bare slug
            elif label == low:
                s = 90
            elif file == low or file.endswith("/" + low):
                s = 85
            elif label.endswith("." + low) or label.split(".")[-1] == low:
                s = 80
            elif file.rsplit("/", 1)[-1].rsplit(".", 1)[0] == low:
                s = 70
            elif low in label:
                s = 50 - min(len(label) - len(low), 30) / 2
            elif low in file:
                s = 30
            else:
                continue
            if n.kind == "folder":
                s -= 5
            scored.append((s, n.degree, nid))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [nid for _, _, nid in scored[:limit]]

    def one(self, term: str) -> str:
        hits = self.find(term, 1)
        if not hits:
            raise LookupError(f"nothing in the graph matches {term!r}")
        return hits[0]


def _cite(g: Graph, e: Edge) -> dict:
    return {"from": g.nodes[e.src].label, "from_id": e.src, "type": e.type, "to": g.nodes[e.dst].label, "to_id": e.dst,
            "provenance": e.provenance, "confidence": e.confidence, "evidence": e.evidence}


def _node(g: Graph, nid: str) -> dict:
    n = g.nodes[nid]
    return {"id": nid, "kind": n.kind, "label": n.label, "file": n.file, "line": n.line, "summary": n.summary,
            "community": n.community, "degree": n.degree}


def explain(g: Graph, term: str, per_type: int = 12) -> dict:
    ix = Index(g)
    nid = ix.one(term)
    groups: dict[str, list[dict]] = {}
    for direction, edges in (("out", ix.out[nid]), ("in", ix.inc[nid])):
        by_type = defaultdict(list)
        for e in edges:
            by_type[e.type].append(e)
        for t, es in by_type.items():
            es.sort(key=lambda e: (e.provenance != EXTRACTED, -g.nodes[e.dst if direction == "out" else e.src].degree))
            groups[f"{t} ({'→' if direction == 'out' else '←'})"] = [_cite(g, e) for e in es[:per_type]] + (
                [{"more": len(es) - per_type}] if len(es) > per_type else [])
    comm = next((c for c in g.meta.get("communities", []) if c["id"] == g.nodes[nid].community), None)
    return {"node": _node(g, nid), "community": comm["label"] if comm else None,
            "also_matched": ix.find(term, 4)[1:], "links": groups}


def path(g: Graph, a: str, b: str) -> dict:
    import networkx as nx
    ix = Index(g)
    src, dst = ix.one(a), ix.one(b)
    G = nx.Graph()
    best: dict[tuple[str, str], Edge] = {}
    for e in g.edges:
        cost = COST.get(e.type, 1.0) + (0 if e.provenance == EXTRACTED else 2 * (1 - e.confidence) + 0.5)
        key = tuple(sorted((e.src, e.dst)))
        if key not in best or cost < G[key[0]][key[1]]["weight"]:
            best[key] = e
            G.add_edge(key[0], key[1], weight=cost)
    try:
        nodes = nx.shortest_path(G, src, dst, weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {"from": _node(g, src), "to": _node(g, dst), "hops": [], "found": False}
    hops = []
    for x, y in zip(nodes, nodes[1:], strict=False):
        e = best[tuple(sorted((x, y)))]
        hops.append({**_cite(g, e), "reversed": e.src != x})
    return {"from": _node(g, src), "to": _node(g, dst), "found": True, "hops": hops,
            "all_extracted": all(h["provenance"] == EXTRACTED for h in hops)}


def _terms(question: str) -> list[str]:
    words = re.findall(r"[A-Za-z_][\w./-]*", question)
    out = []
    for w in words:
        for part in [w] + re.split(r"[_./-]|(?<=[a-z])(?=[A-Z])", w):
            p = part.lower()
            if len(p) >= 3 and p not in STOP and p not in out:
                out.append(p)
    return out


def ask(g: Graph, question: str, max_nodes: int = 40) -> dict:
    """The part of the graph a question is about: nodes whose names match its words, plus their closest links."""
    ix = Index(g)
    terms = _terms(question)
    scores: dict[str, float] = defaultdict(float)
    for nid, n in g.nodes.items():
        if n.kind == "folder":
            continue
        label, file, summ = n.label.lower(), n.file.lower(), n.summary.lower()
        for t in terms:
            if t == label or label.endswith("." + t):
                scores[nid] += 3
            elif t in label:
                scores[nid] += 2
            elif t in file:
                scores[nid] += 0.7
            elif t in summ:
                scores[nid] += 0.5
        if nid in scores:
            scores[nid] += min(n.degree, 40) / 100
    seeds = sorted(scores, key=lambda x: -scores[x])[:8]
    keep = list(dict.fromkeys(seeds))
    for _hop in range(2):
        frontier = []
        for nid in list(keep):
            for e in ix.out[nid] + ix.inc[nid]:
                if e.type == "contains":
                    continue
                other = e.dst if e.src == nid else e.src
                if other not in keep:
                    frontier.append((e.provenance != EXTRACTED, -scores.get(other, 0), -g.nodes[other].degree, other))
        for *_, other in sorted(frontier):
            if len(keep) >= max_nodes:
                break
            if other not in keep:
                keep.append(other)
        if len(keep) >= max_nodes:
            break
    chosen = set(keep)
    edges = [_cite(g, e) for e in g.edges if e.src in chosen and e.dst in chosen and e.type != "contains"]
    edges.sort(key=lambda c: (c["from_id"] not in seeds and c["to_id"] not in seeds, c["provenance"] != EXTRACTED))
    return {"question": question, "terms": terms, "matched": [_node(g, s) for s in seeds],
            "nodes": [_node(g, n) for n in keep], "edges": edges[:120]}


# ---------------------------------------------------------------- text for people (CLI, MCP, /graphify)
def _where(n: dict) -> str:
    return f"{n['file']}:{n['line']}" if n.get("line") else (n.get("file") or n["id"])


def _edge_line(c: dict) -> str:
    prov = "" if c["provenance"] == EXTRACTED else f"  [INFERRED {c['confidence']:.1f}]"
    return f"{c['from']} —{c['type']}→ {c['to']}{prov}  ({c['evidence']})"


def explain_text(r: dict) -> str:
    n = r["node"]
    out = [f"{n['label']}  [{n['kind']}]  {_where(n)}"]
    if n["summary"]:
        out.append(f"  {n['summary']}")
    if r["community"]:
        out.append(f"  community: {r['community']}")
    for group, items in r["links"].items():
        out.append(f"\n{group}:")
        for c in items:
            out.append(f"  … {c['more']} more" if "more" in c else f"  {_edge_line(c)}")
    if r["also_matched"]:
        out.append("\nAlso matched: " + ", ".join(r["also_matched"]))
    return "\n".join(out)


def path_text(r: dict) -> str:
    a, b = r["from"], r["to"]
    if not r["found"]:
        return f"No path between {a['label']} ({_where(a)}) and {b['label']} ({_where(b)})."
    out = [f"{a['label']} → {b['label']}: {len(r['hops'])} hops"
           + (" (all EXTRACTED)" if r["all_extracted"] else " (some INFERRED — check the evidence)")]
    for i, h in enumerate(r["hops"], 1):
        out.append(f"  {i}. {_edge_line(h)}" + ("   (walked backwards)" if h["reversed"] else ""))
    return "\n".join(out)


def ask_text(r: dict) -> str:
    if not r["matched"]:
        return f"Nothing in the graph matches the words in: {r['question']}"
    out = ["Matched: " + ", ".join(f"{m['label']} ({_where(m)})" for m in r["matched"]),
           f"Subgraph: {len(r['nodes'])} nodes, {len(r['edges'])} edges", ""]
    out += [f"  {_edge_line(c)}" for c in r["edges"][:80]]
    if len(r["edges"]) > 80:
        out.append(f"  … {len(r['edges']) - 80} more (use --json)")
    return "\n".join(out)


def symbols(g: Graph, term: str, limit: int = 8) -> list[dict]:
    """Find code by name, not by grep (Serena's idea): kind, file:line, and how many places use it."""
    ix = Index(g)
    out = []
    for nid in ix.find(term, limit):
        n = g.nodes[nid]
        users = {e.src for e in ix.inc[nid] if e.type in ("calls", "imports", "inherits", "uses", "references")}
        out.append({"id": nid, "kind": n.kind, "name": n.label, "file": n.file, "line": n.line, "used_by": len(users),
                    "summary": n.summary})
    return out


def _is_test(path: str) -> bool:
    p = path.replace("\\", "/").lower()
    if not p.endswith((".py", ".ts", ".tsx", ".js", ".jsx")):
        return False
    return "/tests/" in f"/{p}" or p.rsplit("/", 1)[-1].startswith("test_") or ".test." in p or ".spec." in p


IMPACT_EDGES = {"calls", "imports", "inherits", "uses", "references", "mentions", "documents", "links_to",
                "reads_table", "writes_table", "references_table", "runs"}    # "contains"/"defines" are structure, not use


def impact(g: Graph, paths: list[str], depth: int = 2, per_level: int = 40, inferred: bool = False) -> dict:
    """What a change touches (Understand-Anything's diff impact): start at the changed files and everything defined in
    them, then walk incoming edges (who imports, calls, inherits or uses them) up to `depth` hops."""
    ix = Index(g)
    given = {_rel(g, p).lower(): p for p in paths if p.strip()}
    start = {nid for nid, n in g.nodes.items() if n.file and n.file.replace("\\", "/").lower() in given}
    known = {g.nodes[n].file.replace("\\", "/").lower() for n in start}
    unknown = sorted(orig for low, orig in given.items() if low not in known)
    seen, frontier, levels = set(start), set(start), []
    listed = {g.nodes[n].file for n in start}
    all_touched: set[str] = set()
    tests: set[str] = set()
    for _ in range(depth):
        nxt: dict[str, set[str]] = {}
        for nid in frontier:
            for e in ix.inc[nid]:
                if e.type not in IMPACT_EDGES or (e.provenance != EXTRACTED and not inferred) or e.src in seen:
                    continue
                nxt.setdefault(e.src, set()).add(f"{e.type} {g.nodes[nid].label}")
        if not nxt:
            break
        seen |= set(nxt)
        files: dict[str, dict] = {}
        for nid, why in nxt.items():
            f = g.nodes[nid].file or g.nodes[nid].label
            item = files.setdefault(f, {"file": f, "symbols": set(), "why": set(), "test": _is_test(f)})
            item["symbols"].add(g.nodes[nid].label)
            item["why"] |= why
        level = sorted(({**v, "symbols": sorted(v["symbols"])[:6], "why": sorted(v["why"])[:4]} for v in files.values()
                        if v["file"] not in listed), key=lambda x: (x["test"], x["file"]))
        listed |= set(files)
        all_touched |= {x["file"] for x in level}       # counted before the cut, so a big change still lists every test
        tests |= {x["file"] for x in level if x["test"]}
        levels.append(level[:per_level] + ([{"more": len(level) - per_level}] if len(level) > per_level else []))
        frontier = set(nxt)
    changed = sorted({g.nodes[n].file for n in start if g.nodes[n].file})
    return {"changed": changed, "not_in_graph": unknown, "levels": levels, "files_touched": len(all_touched), "tests": sorted(tests)}


def _rel(g: Graph, path: str) -> str:
    """A path as the graph knows it: relative to the graph's folder, forward slashes (absolute or ./ paths work too)."""
    from pathlib import Path
    p = path.strip().replace("\\", "/").removeprefix("./")
    if g.root and Path(path).is_absolute():
        try:
            return Path(path).resolve().relative_to(Path(g.root).resolve()).as_posix()
        except ValueError:
            return p
    return p


def impact_text(r: dict) -> str:
    lines = [f"Changed ({len(r['changed'])}): " + (", ".join(r["changed"]) or "nothing the graph knows")]
    if r["not_in_graph"]:
        lines.append("Not in the graph (new, or rebuild with kbos graphify): " + ", ".join(r["not_in_graph"][:12]))
    for i, level in enumerate(r["levels"], 1):
        lines.append(f"\n{'Directly affected' if i == 1 else f'{i} hops away'} ({sum(1 for x in level if 'file' in x)} files):")
        for x in level:
            if "more" in x:
                lines.append(f"  … {x['more']} more")
            else:
                lines.append(f"  {'[test] ' if x['test'] else ''}{x['file']}: {', '.join(x['why'])}")
    lines.append(f"\n{r['files_touched']} files touched · tests to run: " + (", ".join(r["tests"]) or "none found"))
    return "\n".join(lines)
