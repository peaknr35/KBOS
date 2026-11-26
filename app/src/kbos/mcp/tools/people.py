"""MCP tools (M73 part 3): who (a person's dossier) and owed (what's open with people), for this workspace only.

Both read; neither writes, proposes or merges. There is deliberately no cross-company tool: the owner's view across
workspaces (`kbos owed --all`) is a command only the owner runs."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:
    """Register this area's tools on the server (`tool` is mcp._traced)."""
    from .. import READ, evidence

    @tool(annotations=READ)
    def who(name: str) -> str:
        """Everything KBOS knows about one person in the user's work: their organisation, other names, open actions
        both ways, meetings, last contact, and the user's memories that mention them, each with its source. If the
        name fits more than one person it says which ones: ask the user which one they mean, never pick."""
        from ...world import Ambiguous, NotFound, World
        from ...world.dossier import dossier, render
        try:
            return evidence("kbos-who", render(dossier(World(svc.db.conn), name)))
        except Ambiguous as exc:
            return str(exc)
        except NotFound as exc:
            return f"{exc}. Only the user adds people (kbos contacts add)."

    @tool(annotations=READ)
    def owed(person: str = "", they_owe: bool = False) -> str:
        """What's open with people in this workspace: what the user owes (default) or, with they_owe=True, what others
        owe the user. person: limit to one person (a name, alias or id). Reads only."""
        from ...world import Ambiguous, NotFound, World
        from ...world.store import ME, THEM
        w = World(svc.db.conn)
        try:
            pid = w.one(person)["id"] if person else None
        except (Ambiguous, NotFound) as exc:
            return str(exc)
        lines = []
        for a in w.actions(person_id=pid, direction=THEM if they_owe else ME):
            who_ = a.get("person") or a.get("org") or "someone"
            lines.append(f"{a['id']} {'owes the user' if they_owe else 'the user owes'} {who_}: {a['title']}"
                         + (f" (due {a['due_on']})" if a.get("due_on") else ""))
        return evidence("kbos-owed", "\n".join(lines) or "nothing open")
