"""MCP tools: ask, search_knowledge, wiki_page.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import READ, evidence  # noqa: F401

    # ---------------- knowledge ----------------

    @tool(annotations=READ)
    async def ask(question: str, use_web: bool = False) -> str:
        """Grounded answer from the user's notes (and the web if use_web), with [S#] citations. Not saved as a chat."""
        from ...knowledge.answer import answer_stream
        from ...knowledge.provenance import render
        answer, citations, errors, made = "", [], [], {}
        async for ev in answer_stream(svc, question, use_web=use_web, channel="mcp", persist=False, notes="always"):
            if ev["type"] == "done":
                answer, citations, made = ev.get("answer", ""), ev.get("citations", []), ev.get("provenance") or {}
            elif ev["type"] == "error":
                errors.append(ev["message"])
        if errors and not answer:
            return "KBOS could not answer: " + "; ".join(errors)
        sources = "\n".join(f"[{c['id']}] {c['title']} — {c['location']}" for c in citations)
        return evidence("kbos-answer", answer + (f"\n\nSources:\n{sources}" if sources else "") + f"\n\n{render(made)}")

    @tool(annotations=READ)
    def icm_map(project: str = "", folder: str = "") -> str:
        """The ICM map KBOS built when a folder was ingested: the router (where everything lives, by role: catalog,
        contract, factory, product, dead) or, with folder, that folder's guide and file roles. Walk this before
        searching a project you don't know. Empty project: the projects that have a map. Reads only; files never move
        from here (the owner approves moves with `kbos icm apply`)."""
        from ...knowledge import icm
        base = svc.settings.icm_dir
        if not project:
            rows = icm.maps(base)
            return evidence("kbos-icm", "\n".join(f"{r['project']} ({r['root']})" for r in rows) or "no maps yet")
        m = icm.load(base, project)
        if not m:
            return f"No ICM map for '{project}'. Call icm_map with no project to list them."
        if not folder:
            return evidence("kbos-icm", icm.render_router(m))
        f = next((x for x in m["folders"] if x["path"].lower() == folder.strip("/").lower()), None)
        return evidence("kbos-icm", icm.render_folder(m, f)) if f else f"No folder '{folder}' in {m['project']}'s map."

    @tool(annotations=READ)
    def search_knowledge(query: str, limit: int = 8, collection: str = "", folder: str = "") -> str:
        """Full-text search over imported notes/PDFs/Notion/wiki. collection: '' (all) | main | reference.
        folder: the folder the user works in (their cwd): only that project and general items. "all" or empty: every project."""
        here = _here(folder)
        hits = svc.knowledge.search(query, limit=limit * (4 if here else 1), collection=collection or None)
        hits = [h for h in hits if not _away(h.project, here)][:limit]
        body = "\n\n".join(f"[{n}] {h.title}{' — ' + h.heading if h.heading else ''} ({h.ts[:10]}) {h.location}"
                           f"{'  [project: ' + h.project + ']' if h.project else ''}\n{h.text[:800]}"
                           for n, h in enumerate(hits, 1))
        return evidence("kbos-knowledge", body)

    @tool(annotations=READ)
    def wiki_page(ref: str = "") -> str:
        """Read a wiki page by title or slug. Empty ref returns the wiki index."""
        if not ref.strip():
            return evidence("kbos-wiki", svc.wiki.index_text())
        p = svc.wiki.page(ref)
        if not p:
            return f"No wiki page matches '{ref}'."
        links = ", ".join(b["title"] for b in p.get("backlinks", []))
        return evidence("kbos-wiki", f"# {p.get('title', ref)} ({p.get('type', '')})\n{p.get('body', '')}"
                                     + (f"\n\nLinked from: {links}" if links else ""))

    @tool(annotations=READ)
    def projects(limit: int = 30) -> str:
        """The user's projects, most recently changed first (labels come from folder names)."""
        out = [f"{p['last_change'][:10]}  {p['project']}  ({p['files']} files)"
               + (f"  latest: {p['recent'][0]['title']}" if p.get("recent") else "")
               for p in svc.knowledge.projects(limit)]
        return evidence("kbos-projects", "\n".join(out))
