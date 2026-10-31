"""Brain ids and scopes.

A brain id is `all` (the root), `project:<name>` (a project folder) or `project:<name>/<sub/folder>` (a folder inside
it, forward slashes, relative to the project's root folder). Client scopes (`client:<name>`) are brains too: they
hold memories, runs and vocabulary, not files.

An event's scope is the deepest brain it belongs to, decided when it's written (runtime/events.py, storage.activity):
an explicit `scope`, else the document or file it is about, else its run's scope. A brain hears its own events and
every event below it: `scope = id OR id/… ` (an index range, not a LIKE scan).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import PurePosixPath

from . import ROOT

ID = re.compile(r"^(all|(project|client):[^/\x00]+(/[^\x00]+)?)$")
_run_scopes: dict[str, str | None] = {}
_RUN_CACHE = 2000


def valid(brain_id: str) -> bool:
    return bool(ID.match(brain_id or "")) and ".." not in (brain_id or "")


def parts(brain_id: str) -> tuple[str, str, str]:
    """(kind, name, subpath): ('root','',''), ('project','KBOS','app/web'), ('client','acme','')."""
    if not brain_id or brain_id == ROOT:
        return "root", "", ""
    kind, _, rest = brain_id.partition(":")
    name, _, sub = rest.partition("/")
    return kind, name, sub.strip("/")


def make(project: str, sub: str = "") -> str:
    sub = sub.strip("/")
    return f"project:{project}" + (f"/{sub}" if sub else "")


def parent(brain_id: str) -> str:
    kind, name, sub = parts(brain_id)
    if kind == "root":
        return ROOT
    if sub:
        up = str(PurePosixPath(sub).parent)
        return make(name, "" if up == "." else up) if kind == "project" else f"{kind}:{name}"
    return ROOT


def norm_path(p: str) -> str:
    return (p or "").replace("\\", "/")


@lru_cache(maxsize=512)
def _root_cached(project: str, sample: tuple[str, ...]) -> str:
    """The project's root folder: the path up to the segment named like the project, else the common folder."""
    best = None
    for loc in sample:
        segs = loc.split("/")
        for i, s in enumerate(segs[:-1]):
            if s == project:
                cand = "/".join(segs[: i + 1])
                best = cand if best is None or len(cand) < len(best) else best
                break
    if best:
        return best
    dirs = [loc.rsplit("/", 1)[0] for loc in sample if "/" in loc]
    if not dirs:
        return ""
    common = dirs[0]
    for d in dirs[1:]:
        while common and not (d == common or d.startswith(common + "/")):
            common = common.rsplit("/", 1)[0] if "/" in common else ""
    return common


_roots: dict[str, str] = {}


def project_root(conn, project: str) -> str:
    """Cached per project: a project's root folder doesn't move (a re-import under a new path gets a new project)."""
    if project in _roots:
        return _roots[project]
    sample = tuple(norm_path(r[0]) for r in conn.execute(
        "SELECT location FROM documents WHERE project=? AND source != 'wiki' AND location != '' LIMIT 200", (project,)))
    root = _root_cached(project, sample)
    if sample:
        if len(_roots) > 4000:
            _roots.clear()
        _roots[project] = root
    return root


def doc_scope(conn, doc_id: str | None = None, location: str | None = None, project: str | None = None) -> str | None:
    """The brain a document lives in: its project, then its folder below the project's root."""
    if doc_id and (location is None or project is None):
        r = conn.execute("SELECT location, project FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not r:
            return None
        location, project = r[0], r[1]
    if not project:
        return None
    loc, root = norm_path(location or ""), project_root(conn, project)
    folder = loc.rsplit("/", 1)[0] if "/" in loc else ""
    sub = folder[len(root):].strip("/") if root and (folder == root or folder.startswith(root + "/")) else ""
    return make(project, sub)


def run_scope(conn, run_id: str) -> str | None:
    """A run's brain: the **Scope:** line of its spec (a board card's project, a client scope), cached per run."""
    if not run_id or run_id.startswith("_"):
        return None
    if run_id in _run_scopes:
        return _run_scopes[run_id]
    r = conn.execute("SELECT spec FROM runs WHERE id=?", (run_id,)).fetchone()
    m = re.search(r"\*\*Scope:\*\*\s*(\S+)", (r[0] if r else "") or "")
    scope = m.group(1) if m and valid(m.group(1)) else None
    if len(_run_scopes) > _RUN_CACHE:
        _run_scopes.clear()
    if r:                                              # a run that doesn't exist yet may get its spec later
        _run_scopes[run_id] = scope
    return scope


def event_scope(conn, run_id: str, data: dict | None) -> str | None:
    """Decide an event's brain when it is written. Never raises: an unknown scope is just the root."""
    try:
        d = data or {}
        s = d.get("scope")
        if isinstance(s, str) and valid(s) and s != ROOT:
            return s
        for key in ("document_id", "doc_id"):
            if d.get(key):
                found = doc_scope(conn, str(d[key]))
                if found:
                    return found
        return run_scope(conn, run_id)
    except Exception:  # noqa: BLE001 - tagging is extra; an event is never lost over it
        return None


def forget_run(run_id: str) -> None:
    _run_scopes.pop(run_id, None)


class Filter:
    """SQL predicates that limit a query to one brain. The root has none (the numbers stay exactly what they were)."""

    def __init__(self, conn, brain_id: str):
        self.id = brain_id if valid(brain_id) else ROOT
        self.kind, self.name, self.sub = parts(self.id)
        self.root = self.kind == "root"
        self.root_path = project_root(conn, self.name) if self.kind == "project" else ""

    # documents (alias d)
    def docs(self) -> tuple[str, list]:
        if self.root:
            return "1=1", []
        if self.kind != "project":
            return "0", []
        if not self.sub:
            return "d.project = ?", [self.name]
        prefix = f"{self.root_path}/{self.sub}/" if self.root_path else f"{self.sub}/"
        return ("d.project = ? AND replace(d.location, '\\', '/') >= ? AND replace(d.location, '\\', '/') < ?",
                [self.name, prefix, prefix[:-1] + "0"])

    # events (alias e): this brain and everything below it
    def events(self) -> tuple[str, list]:
        if self.root:
            return "1=1", []
        return "(e.scope = ? OR (e.scope >= ? AND e.scope < ?))", [self.id, self.id + "/", self.id + "0"]

    # memories (alias m): memories saved in this brain's scope
    def memories(self) -> tuple[str, list]:
        if self.root:
            return "1=1", []
        if self.kind == "project" and not self.sub:
            return "(m.scope IN (?, ?) OR (m.scope >= ? AND m.scope < ?))", [self.id, f"client:{self.name}", self.id + "/", self.id + "0"]
        return "m.scope = ?", [self.id]

    # runs (alias r): a run whose spec names this scope, or any run with an event in this brain
    def runs(self) -> tuple[str, list]:
        if self.root:
            return "1=1", []
        ev, ep = self.events()
        return (f"(r.spec LIKE ? OR r.id IN (SELECT DISTINCT e.run_id FROM events e WHERE {ev} AND e.run_id != '_system'))",
                [f"%**Scope:** {self.id}%", *ep])

    # board cards (alias b)
    def cards(self) -> tuple[str, list]:
        if self.root:
            return "1=1", []
        if self.kind == "project" and not self.sub:
            return "b.project = ?", [self.name]
        rw, rp = self.runs()
        return f"b.run_id IN (SELECT r.id FROM runs r WHERE {rw})", rp


def data_scope(data: str | dict | None) -> str | None:
    d = json.loads(data) if isinstance(data, str) else (data or {})
    return d.get("scope") if isinstance(d, dict) else None
