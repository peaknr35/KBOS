"""What the graph says about the project: communities (Louvain, fixed seed so re-runs agree), hub ("god") nodes,
surprising links between far-apart parts, and files nothing connects to."""

from __future__ import annotations

from collections import Counter

from .model import EXTRACTED, Graph

STRUCTURAL = {"contains"}               # folder layout: left out of communities and hubs (it's already the tree)
NOT_HUBS = {"folder", "section"}


def _nx(g: Graph):
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(n for n, node in g.nodes.items() if node.kind != "folder")
    for e in g.edges:
        if e.type in STRUCTURAL or e.src not in G or e.dst not in G:
            continue
        w = e.confidence if e.provenance != EXTRACTED else 1.0
        if G.has_edge(e.src, e.dst):
            G[e.src][e.dst]["weight"] += w
        else:
            G.add_edge(e.src, e.dst, weight=w)
    return G


def _top_folder(path: str) -> str:
    """The folder a file sits in, as its last two names (a label, not a path)."""
    return "/".join(path.split("/")[:-1][-2:]) or "(root)"


def is_test(path: str) -> bool:
    low = path.lower()
    name = low.rsplit("/", 1)[-1]
    return (name.startswith("test_") or name.endswith(("_test.py", "_test.go")) or ".test." in name or ".spec." in name
            or "/tests/" in f"/{low}" or "/test/" in f"/{low}" or "__tests__" in low)


def analyze(g: Graph) -> dict:
    import networkx as nx
    G = _nx(g)
    degree = Counter()
    for e in g.edges:
        if e.type not in STRUCTURAL:
            degree[e.src] += 1
            degree[e.dst] += 1
    for nid, node in g.nodes.items():
        node.degree = degree.get(nid, 0)

    connected = G.subgraph([n for n in G if G.degree(n) > 0])
    comms = nx.community.louvain_communities(connected, weight="weight", seed=42, resolution=1.0) if connected.number_of_nodes() else []
    comms = sorted((c for c in comms if len(c) >= 3), key=len, reverse=True)
    communities = []
    for i, members in enumerate(comms):
        for m in members:
            g.nodes[m].community = i
        hubs = sorted(members, key=lambda m: -degree.get(m, 0))
        files = [g.nodes[m].file for m in members if g.nodes[m].file and g.nodes[m].kind != "wiki_page"]
        where = Counter(_top_folder(f) for f in files).most_common(1)
        label = g.nodes[hubs[0]].label
        communities.append({"id": i, "size": len(members), "label": f"{where[0][0] if where else '—'} · {label}",
                            "hubs": hubs[:5], "folder": where[0][0] if where else ""})

    hubs = [n for n, _ in degree.most_common() if g.nodes[n].kind not in NOT_HUBS][:12]

    surprising = []
    for e in g.edges:
        if e.type in STRUCTURAL or e.type == "defines":
            continue
        a, b = g.nodes[e.src], g.nodes[e.dst]
        if (a.community < 0 or b.community < 0 or a.community == b.community or not a.file or not b.file
                or is_test(a.file) or is_test(b.file)):
            continue
        pa, pb = a.file.split("/")[:-1], b.file.split("/")[:-1]
        shared = 0
        for x, y in zip(pa, pb, strict=False):
            if x != y:
                break
            shared += 1
        distance = (len(pa) - shared) + (len(pb) - shared)
        if distance >= 3:
            surprising.append((e.provenance == EXTRACTED, distance, e))
    surprising.sort(key=lambda t: (not t[0], -t[1]))
    seen_pairs, picked = set(), []
    for _, _dist, e in surprising:
        pair = (g.nodes[e.src].file.rsplit("/", 1)[0], g.nodes[e.dst].file.rsplit("/", 1)[0])
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        picked.append(e)
        if len(picked) == 10:
            break

    code_kinds = {"file", "script"}
    orphans = sorted(n for n, node in g.nodes.items()
                     if node.kind in code_kinds and node.lang not in ("json", "yaml", "yml", "toml", "ini", "cfg", "css", "scss")
                     and degree.get(n, 0) == 0)
    return {"communities": communities, "hubs": hubs, "surprising": picked, "orphans": orphans}
