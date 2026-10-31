"""Nerves between brains (M41): which child brains of a brain are connected, and how strongly.

Two kinds of real connection, counted, never guessed:
- shared vocabulary: the same official term tags documents in both brains (vocab term_links);
- shared synthesis: a wiki page compiled from documents in both brains (its derived_from).
(Memory sources and work records don't point at documents yet, so they can't wire brains together; when they do,
they'll count here too.)
"""

from __future__ import annotations

import json
from itertools import combinations

from .scope import Filter, norm_path
from .tree import node

MAX_BRAINS = 24
MAX_EDGES = 40


def _doc_to_child(conn, parent_id: str, kids: list[dict]) -> dict[str, str]:
    """Each document under the parent → the child brain it belongs to."""
    f = Filter(conn, parent_id)
    out: dict[str, str] = {}
    if f.root:
        names = {k["label"]: k["id"] for k in kids}
        for doc_id, project in conn.execute("SELECT id, project FROM documents WHERE source != 'wiki' AND project != ''"):
            if project in names:
                out[doc_id] = names[project]
        return out
    dw, dp = f.docs()
    base = (f"{f.root_path}/{f.sub}" if f.sub else f.root_path).strip("/")
    names = {k["label"]: k["id"] for k in kids}
    for doc_id, loc in conn.execute(f"SELECT d.id, d.location FROM documents d WHERE {dw} AND d.source != 'wiki'", dp):
        rest = norm_path(loc)[len(base):].lstrip("/")
        if "/" in rest and rest.split("/", 1)[0] in names:
            out[doc_id] = names[rest.split("/", 1)[0]]
    return out


def nerves(svc, brain_id: str) -> list[dict]:
    """[{a, b, weight, terms, pages}] between this brain's child brains, strongest first."""
    conn = svc.db.conn
    kids = node(conn, brain_id)["children"][:MAX_BRAINS]
    if len(kids) < 2:
        return []
    owner = _doc_to_child(conn, brain_id, kids)
    terms: dict[str, set[str]] = {k["id"]: set() for k in kids}
    try:
        for doc_id, term_id in conn.execute("SELECT document_id, term_id FROM term_links WHERE document_id != ''"):
            if doc_id in owner:
                terms[owner[doc_id]].add(term_id)
    except Exception:  # noqa: BLE001 - before migration 0020
        pass
    pages: dict[tuple[str, str], int] = {}
    for (meta,) in conn.execute("SELECT metadata FROM documents WHERE source='wiki'"):
        src = (json.loads(meta or "{}") or {}).get("derived_from") or []
        hit = sorted({owner[s] for s in src if s in owner})
        for a, b in combinations(hit, 2):
            pages[(a, b)] = pages.get((a, b), 0) + 1
    edges = []
    for a, b in combinations(sorted(terms), 2):
        shared = len(terms[a] & terms[b])
        wp = pages.get((a, b), 0)
        if shared or wp:
            edges.append({"a": a, "b": b, "terms": shared, "pages": wp, "weight": shared + 2 * wp})
    edges.sort(key=lambda e: -e["weight"])
    return edges[:MAX_EDGES]
