"""`kbos who "<name>"` and MCP `who` (M73 part 3): one person, and everything linked to them. Reads only.

The name is resolved first (`World.one`): two matches raise `Ambiguous` ("which one?"), never a guess. Then the dossier
gathers the person's org, other names, identifiers, meetings, open actions both ways, interactions, last contact, and
their memories, each memory with its source.

`COVERS` names every table that links to a person and the dossier part that shows it. `EXCUSED` lists tables that link
to a person on purpose but aren't shown. A test reads the live schema: a new table with a `person_id` that is in
neither list fails it (the linkage check).
"""

from __future__ import annotations

import re

from . import vocab as V
from .store import World

COVERS = {
    "world_aliases": "aliases",
    "world_identifiers": "identifiers",
    "world_meeting_people": "meetings",
    "world_actions": "actions",
    "world_interactions": "interactions",
}
EXCUSED: dict[str, str] = {}


def _memories(conn, names: list[str], limit: int) -> list[dict]:
    """Active memories that name the person (by name or alias), each with where it came from."""
    terms = [t for n in names for t in [n.strip()] if len(t) >= 3]
    if not terms:
        return []
    match = " OR ".join('"' + re.sub(r'["]', "", t) + '"' for t in terms)
    try:
        rows = conn.execute(
            "SELECT m.id, m.kind, m.content, m.created_at FROM memories_fts f JOIN memories m ON m.id=f.id "
            "WHERE memories_fts MATCH ? AND m.status='active' ORDER BY m.updated_at DESC LIMIT ?", (match, limit)).fetchall()
    except Exception:  # noqa: BLE001 - a name FTS can't parse finds nothing, it doesn't fail the dossier
        return []
    out = []
    for r in rows:
        src = conn.execute("SELECT source_type, excerpt FROM memory_sources WHERE memory_id=? ORDER BY rowid LIMIT 1",
                           (r["id"],)).fetchone()
        out.append({**dict(r), "source": src["source_type"] if src else "", "excerpt": (src["excerpt"] if src else "")[:120]})
    return out


def dossier(world: World, name: str, memories: int = 10) -> dict:
    p = world.one(name)                       # raises Ambiguous / NotFound: the caller says "which one?"
    pid, conn = p["id"], world.conn
    meetings = [dict(r) for r in conn.execute(
        "SELECT m.id, m.title, m.held_on, m.kind FROM world_meetings m JOIN world_meeting_people mp ON mp.meeting_id=m.id "
        "WHERE mp.person_id=? ORDER BY m.held_on DESC", (pid,))]
    interactions = [dict(r) for r in conn.execute(
        "SELECT kind, happened_at, summary FROM world_interactions WHERE person_id=? ORDER BY happened_at DESC", (pid,))]
    actions = world.actions(person_id=pid)
    return {
        "person": {k: p[k] for k in ("id", "name", "org", "role", "note")},
        "aliases": p["aliases"],
        "identifiers": p["identifiers"],
        "meetings": meetings,
        "actions": {"you_owe": [a for a in actions if a["direction"] == V.ACTION_DIRECTIONS[0]],
                    "they_owe": [a for a in actions if a["direction"] == V.ACTION_DIRECTIONS[1]]},
        "interactions": interactions,
        "last_contact": world.last_contact(pid),
        "memories": _memories(conn, [p["name"], *p["aliases"]], memories),
    }


def render(d: dict) -> str:
    """The dossier as plain lines (the CLI and the MCP tool print the same thing)."""
    p = d["person"]
    head = p["name"] + (f" ({p['org']})" if p.get("org") else "") + (f", {p['role']}" if p.get("role") else "")
    lines = [head + f"  [{p['id']}]"]
    if d["aliases"]:
        lines.append("also called: " + ", ".join(d["aliases"]))
    lines += [f"{i['kind']}: {i['value']}" for i in d["identifiers"]]
    lc = d["last_contact"]
    lines.append(f"last contact: {lc['at'][:10]} ({lc['kind']}) {lc['summary']}".rstrip() if lc else "last contact: none recorded")
    for label, key in (("you owe them", "you_owe"), ("they owe you", "they_owe")):
        for a in d["actions"][key]:
            lines.append(f"{label}: {a['title']}" + (f" (due {a['due_on']})" if a.get("due_on") else "") + f"  [{a['id']}]")
    lines += [f"meeting {m['held_on'][:10]}: {m['title']}" for m in d["meetings"][:10]]
    lines += [f"{i['kind']} {i['happened_at'][:10]}: {i['summary']}" for i in d["interactions"][:10]]
    for m in d["memories"]:
        lines.append(f"memory [{m['kind']}] {m['content']}  (from {m['source'] or 'unknown'}, {m['created_at'][:10]}, {m['id']})")
    return "\n".join(lines)
