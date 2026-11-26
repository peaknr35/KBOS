"""MCP tools: brain_state, projects, jobs.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import READ, SimpleNamespace, _j  # noqa: F401

    # ---------------- system ----------------

    @tool(annotations=READ)
    def brain_state() -> str:
        """Counts for every region of the brain: documents, wiki pages, memories, runs, tokens/cost in the last 24h."""
        from ...api.routes_brain import brain
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(services=svc)))
        return _j(brain(request, None))

    @tool(annotations=READ)
    def jobs(hours: int = 24) -> str:
        """Background jobs (imports, syncs, wiki builds) seen in the last N hours, running first."""
        from ...jobs import current_jobs
        keep = ("name", "status", "done", "total", "unit", "current", "detail", "updated_at")
        return _j([{k: j.get(k) for k in keep} for j in current_jobs(svc.db.conn, hours)]) or "[]"
