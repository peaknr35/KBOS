"""A brain's child brains (M40): its subfolders, each a full brain of its own, built only when you open the parent.

The root's children are your projects (and client scopes). A project's children are the folders directly inside its
root folder, and so on down to folders that only hold files. Each child carries its size (documents below it), so the
parent can draw it as a dot of the right size, and when it last did something (so the dot pulses only for real).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from . import ROOT
from .scope import Filter, make, parent, parts, valid

MAX_CHILDREN = 60
TTL_S = 120.0
ACTIVE_MIN = 10
_cache: dict[str, tuple[float, dict]] = {}


def label(brain_id: str) -> str:
    kind, name, sub = parts(brain_id)
    if kind == "root":
        return "All brains"
    if sub:
        return sub.rsplit("/", 1)[-1]
    return name if kind == "project" else f"{name} (client)"


def breadcrumbs(brain_id: str) -> list[dict]:
    out, cur = [], brain_id
    while True:
        out.append({"id": cur, "label": label(cur)})
        if cur == ROOT:
            break
        cur = parent(cur)
    return list(reversed(out))


def _active(conn, brain_id: str) -> dict[str, str]:
    """Child scope → newest event time in the last few minutes (what makes a dot pulse)."""
    since = (datetime.now(timezone.utc) - timedelta(minutes=ACTIVE_MIN)).isoformat(timespec="seconds")
    if brain_id == ROOT:
        q, p = "SELECT scope, MAX(created_at) FROM events WHERE scope IS NOT NULL AND created_at >= ? GROUP BY scope", [since]
    else:
        q = "SELECT scope, MAX(created_at) FROM events WHERE (scope = ? OR (scope >= ? AND scope < ?)) AND created_at >= ? GROUP BY scope"
        p = [brain_id, brain_id + "/", brain_id + "0", since]
    try:
        return {r[0]: r[1] for r in conn.execute(q, p)}
    except Exception:  # noqa: BLE001 - before migration 0025
        return {}


def _root_children(conn) -> list[dict]:
    # wiki pages carry no project, so this reads only the project index (no table scan on a big library)
    kids = [{"id": make(p), "label": p, "total": n} for p, n in conn.execute(
        "SELECT project, COUNT(*) FROM documents WHERE project != '' GROUP BY project")]
    try:
        for (scope,) in conn.execute("SELECT DISTINCT scope FROM memories WHERE scope LIKE 'client:%' AND status='active'"):
            if valid(scope):
                n = conn.execute("SELECT COUNT(*) FROM memories WHERE scope=? AND status='active'", (scope,)).fetchone()[0]
                kids.append({"id": scope, "label": label(scope), "total": n})
    except Exception:  # noqa: BLE001
        pass
    return kids


def _folder_children(conn, f: Filter) -> tuple[list[dict], int, int]:
    """(subfolders with their sizes, files directly here, all files below)."""
    dw, dp = f.docs()
    base = f"{f.root_path}/{f.sub}" if f.sub else f.root_path
    base = base.strip("/")
    sizes: dict[str, int] = {}
    here = total = 0
    for (loc,) in conn.execute(f"SELECT replace(d.location, '\\', '/') FROM documents d WHERE {dw} AND d.source != 'wiki'", dp):
        total += 1
        rest = loc[len(base):].lstrip("/") if base and loc.startswith(base) else loc
        if "/" in rest:
            sizes[rest.split("/", 1)[0]] = sizes.get(rest.split("/", 1)[0], 0) + 1
        else:
            here += 1
    kids = [{"id": make(f.name, f"{f.sub}/{name}" if f.sub else name), "label": name, "total": n} for name, n in sizes.items()]
    return kids, here, total


def node(conn, brain_id: str = ROOT) -> dict:
    """{id, label, kind, parent, breadcrumbs, items_here, total, children[{id,label,total,active_at}], more}"""
    brain_id = brain_id if valid(brain_id) else ROOT
    hit = _cache.get(brain_id)
    if hit and time.time() - hit[0] < TTL_S:
        out = dict(hit[1])
    else:
        f = Filter(conn, brain_id)
        if f.root:
            kids = _root_children(conn)
            here, total = 0, sum(k["total"] for k in kids)
        elif f.kind == "project":
            kids, here, total = _folder_children(conn, f)
        else:
            kids, here, total = [], 0, 0
        kids.sort(key=lambda k: (-k["total"], k["label"].lower()))
        out = {"id": brain_id, "label": label(brain_id), "kind": f.kind, "parent": None if f.root else parent(brain_id),
               "breadcrumbs": breadcrumbs(brain_id), "items_here": here, "total": total,
               "children": kids[:MAX_CHILDREN], "more": max(0, len(kids) - MAX_CHILDREN)}
        _cache[brain_id] = (time.time(), out)
        if len(_cache) > 500:
            _cache.pop(next(iter(_cache)))
        out = dict(out)
    active = _active(conn, brain_id)
    out["children"] = [{**k, "active_at": max((t for s, t in active.items() if s == k["id"] or s.startswith(k["id"] + "/")),
                                              default=None)} for k in out["children"]]
    return out


def invalidate(brain_id: str | None = None) -> None:
    if brain_id is None:
        _cache.clear()
    else:
        _cache.pop(brain_id, None)
