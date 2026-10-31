"""The vocabulary as a graph (`kbos vocab graph`): terms and the documents tagged with them as nodes, named
relationships and tags as edges, each EXTRACTED (the text or you said it) or INFERRED (a model's pick, with its
confidence). Written in graphify's format, so `kbos graph ask|explain|path` and the graph viewer work on it."""

from __future__ import annotations

from ..graphify import _register, graphs_dir
from ..graphify.analyze import analyze
from ..graphify.html import write_html
from ..graphify.model import Edge, Graph, Node
from ..graphify.report import write_report
from . import store


def build(svc, scope: str = "global") -> dict:
    conn = svc.db.conn
    scopes = store.scopes_for(scope)
    name = "vocab-" + ("global" if scope == "global" else scope.replace(":", "-").replace(" ", "-").lower())
    g = Graph(name, f"kbos://vocabulary/{scope}")
    terms = [t for s in scopes for t in store.listing(conn, scope=s, status="active")]
    for t in terms:
        g.add_node(Node(t["id"], "term", t["pref_label"], summary=f"{t['type']}: {t['definition'] or ''}"[:160]))
    for t in terms:
        for b in t["broader"]:
            g.add_edge(Edge(t["id"], b, "broader"))
        for lk in store.links_for(conn, term_id=t["id"]):
            if lk["term_id"] != t["id"]:
                continue
            if lk["relation"] == "mentions":
                doc = conn.execute("SELECT title, location FROM documents WHERE id=?", (lk["document_id"],)).fetchone()
                if not doc:
                    continue
                g.add_node(Node(lk["document_id"], "doc", doc["title"], file=doc["location"] or ""))
                g.add_edge(Edge(lk["document_id"], t["id"], "tagged_with", lk["provenance"], lk["confidence"], lk["passage"] or ""))
            else:
                g.add_edge(Edge(t["id"], lk["target_id"], lk["relation"], lk["provenance"], lk["confidence"],
                                lk["passage"] or ("glossary" if not lk["document_id"] else lk["document_id"])))
    found = analyze(g)
    out = graphs_dir(svc.settings) / name
    out.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    g.meta = {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "communities": [dict(c) for c in found["communities"]]}
    g.save(out / "graph.json")
    (out / "GRAPH_REPORT.md").write_text(write_report(g, found, {"files": 0, "parsed": 0, "cached": 0, "seconds": 0,
                                                                 "unresolved": 0, "wiki_pages": 0}), encoding="utf-8")
    write_html(g, out / "graph.html")
    _register(out.parent, name, g.root, g)
    return {"name": name, "out": str(out), "nodes": len(g.nodes), "edges": len(g.edges)}
