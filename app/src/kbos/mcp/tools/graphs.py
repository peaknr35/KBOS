"""MCP tools: project graphs: graph_list, graph_explain, graph_path, graph_ask, graph_impact, find_symbol.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import READ, _j, evidence  # noqa: F401

    # ---------------- project graphs (kbos graphify <folder>) ----------------

    def _graph(graph: str):
        from ...graphify import find_graph
        from ...graphify.query import load
        return load(find_graph(svc.settings, graph or None))

    def _graph_call(fn) -> str:
        try:
            return fn()
        except (FileNotFoundError, LookupError) as e:
            return str(e)

    @tool(annotations=READ)
    def graph_list() -> str:
        """Project graphs built with `kbos graphify <folder>`: name, folder, size, when built."""
        from ...graphify import list_graphs
        return _j(list_graphs(svc.settings)) or "{}"

    @tool(annotations=READ)
    def graph_explain(name: str, graph: str = "") -> str:
        """One thing in a project graph (file, class, function, table, doc…) and everything linked to it, grouped
        by edge type, each edge EXTRACTED or INFERRED with the file:line it came from. graph: name or folder
        (default: the most recently built)."""
        from ...graphify import query as q
        return _graph_call(lambda: evidence("kbos-graph", q.explain_text(q.explain(_graph(graph), name))))

    @tool(annotations=READ)
    def graph_path(a: str, b: str, graph: str = "") -> str:
        """The shortest chain of links between two things in a project graph (prefers EXTRACTED links)."""
        from ...graphify import query as q
        return _graph_call(lambda: evidence("kbos-graph", q.path_text(q.path(_graph(graph), a, b))))

    @tool(annotations=READ)
    def graph_impact(files: list[str] | None = None, graph: str = "", depth: int = 2) -> str:
        """What a change touches: from the changed files (default: git diff + new files in the graph's folder),
        everything that imports, calls, inherits or documents them, up to `depth` hops, and the tests to run."""
        from ...cli.main import _changed_files
        from ...graphify import query as q

        def run():
            g = _graph(graph)
            return evidence("kbos-graph", q.impact_text(q.impact(g, files or _changed_files(g.root), depth=depth)))
        return _graph_call(run)

    @tool(annotations=READ)
    def find_symbol(name: str, graph: str = "") -> str:
        """Find a function, class, file or table by name in a project graph: kind, file:line, how many places use it.
        Cheaper than reading files to find where something lives."""
        from ...graphify import query as q
        return _graph_call(lambda: evidence("kbos-graph", "\n".join(
            f"{h['kind']} {h['name']} · {h['file']}:{h['line']} · used by {h['used_by']}" for h in q.symbols(_graph(graph), name))
            or f"no match for {name}"))

    @tool(annotations=READ)
    def graph_ask(question: str, graph: str = "", max_nodes: int = 40) -> str:
        """The part of a project graph a plain-language question is about: matched nodes and the cited edges
        between them. Read the evidence lines; answer from them."""
        from ...graphify import query as q
        return _graph_call(lambda: evidence("kbos-graph", q.ask_text(q.ask(_graph(graph), question, max_nodes))))
