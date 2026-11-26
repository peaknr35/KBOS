"""MCP tools: recall, remember, memory review, decisions, today, handoff.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import Context, HANDOFF_PREFIX, READ, SCOPE, WRITE, _caller, _memory_line, evidence  # noqa: F401

    # ---------------- memory ----------------

    @tool(annotations=READ)
    def recall(query: str = "", recent_days: int = 0, limit: int = 10, scope: str = "global", as_of: str = "",
               folder: str = "") -> str:
        """Search the user's memories (preferences, facts, decisions, commitments, threads). Empty query or
        recent_days>0 lists what was saved recently instead. scope: also a project's or client's own memories
        ("project:Harbor", "client:acme"); global ones always come too. as_of ("2026-03-01"): what was true on that
        date. Lines marked DISPUTED are unresolved contradictions: ask the user which is right, don't pick one.
        folder: the folder the user works in (their cwd): only that project and general items. "all" or empty: every project. (An explicit scope wins.)"""
        m = svc.memory
        here = _here(folder)
        if here and scope == "global":
            scope = here
        if recent_days or not query.strip():
            items = [i for i in m.recent(days=recent_days or 7, limit=limit * 5)
                     if not _away(i.get("scope"), here) and not _away(i.get("project"), here)][:limit]
            return evidence("kbos-memory", "\n".join(_memory_line(i, svc.db.conn) for i in items))
        try:
            p = m.recall(query, scope=scope, budget_tokens=10_000, as_of=as_of or None)
        except ValueError as exc:
            return str(exc)
        lines = [_memory_line(i, svc.db.conn) for i in p.items[:limit]]
        lines += [_memory_line(d, svc.db.conn) + " DISPUTED: contradicts an older memory, not settled"
                  for d in (m.get(i) for i in p.disputed) if d]
        return evidence("kbos-memory", "\n".join(lines))

    @tool(annotations=READ)
    def memory_review(limit: int = 20) -> str:
        """Memories waiting for the user: proposals (someone else's words, standing instructions, replacements) and
        conflicts, each with its source and what it contradicts. Read only on purpose: only the user approves, in the
        dashboard (Memory → Review) or with `kbos memory approve <id>`. Tell them what is waiting; never approve."""
        out = []
        for q in svc.memory.review_queue(limit=limit):
            rival = f" | contradicts: {q['rival']['content']}" if q.get("rival") else ""
            src = f" | from: {q['source'].get('label') or q['source']['source_type']}" if q.get("source") else ""
            out.append(f"{q['id']} [{q['status']}, {q['kind']}] {q['content']}{rival}{src}")
        return evidence("kbos-memory-review", "\n".join(out) or "nothing waiting")

    @tool(annotations=WRITE)
    def remember(text: str, kind: str = "note", pinned: bool = False, scope: str = "global",
                 ctx: Context | None = None) -> str:
        """Save a memory. kind: preference | fact | commitment | decision | note | thread. Secrets are refused.
        scope: "global" (default) or "project:<name>" / "client:<name>" so it is only recalled there."""
        if kind not in ("preference", "fact", "commitment", "decision", "note", "thread"):
            return f"Not saved: unknown kind '{kind}'."
        if not SCOPE.fullmatch(scope):
            return "Not saved: scope is global, project:<name> or client:<name>."
        d = svc.memory.remember(text, kind=kind, pinned=pinned, source=("claude", f"mcp:{_caller(ctx)}"), scope=scope)
        return f"Memory {d.action}: {d.memory_id or '-'} ({kind}{', pinned' if pinned else ''}). {d.reason}".strip()

    @tool(annotations=READ)
    def decisions(due_only: bool = False, limit: int = 20) -> str:
        """The user's decision records: conclusion, the assumptions it rests on, what would change it, review date, outcome.
        due_only=True lists the ones whose review date has come (ask the user how they turned out)."""
        from ...memory.semantic.decisions import render
        items = svc.decisions.due() if due_only else svc.decisions.list(limit=limit)
        return evidence("kbos-decisions", "\n\n".join(render(d) for d in items) or "No decision records.")

    @tool(annotations=WRITE)
    def decide(title: str = "", conclusion: str = "", assumptions: list[str] | None = None, flips_if: list[str] | None = None,
               question: str = "", review: str = "30d", decision_id: str = "", outcome: str = "",
               ctx: Context | None = None) -> str:
        """Record a decision the user made (title, conclusion, the assumptions it rests on, what would change it, when to
        review: 30d / 2w / YYYY-MM-DD). With decision_id + outcome (no title needed): record how an earlier decision
        turned out instead. The record names this tool as who wrote it down."""
        from ...memory.semantic.decisions import render
        if decision_id:
            if not outcome.strip():
                return "Nothing recorded: pass the outcome text with decision_id."
            try:
                return render(svc.decisions.outcome(decision_id, outcome, source=("claude", f"decision:{decision_id}@{_caller(ctx)}")))
            except KeyError:
                return f"No decision {decision_id}."
        if not title.strip():
            return ("Nothing recorded: a new decision needs a title (to record how an earlier one turned out, pass "
                    "decision_id + outcome).")
        try:
            d = svc.decisions.record(title, conclusion, question=question, assumptions=assumptions or [],
                                     flips_if=flips_if or [], review=review or None, decided_by=f"mcp:{_caller(ctx)}")
        except ValueError as exc:
            return f"Nothing recorded: {exc}."
        return render(d)

    @tool(annotations=READ)
    def today(folder: str = "") -> str:
        """Start-of-day briefing: suggested focus, open threads, questions from workers, blocked/active runs, calendar.
        folder: the folder the user works in (their cwd): only that project and general items. "all" or empty: every project."""
        from ...memory.reports.briefing import render_briefing
        return evidence("kbos-briefing", render_briefing(svc.memory.today(_here(folder))))

    @tool(annotations=WRITE)
    def handoff(note: str = "", ctx: Context | None = None) -> str:
        """Session handoff. With a note: save it for the next session (memory kind 'thread', prefixed 'handoff:').
        Without a note: read the latest handoffs (no change)."""
        if note.strip():
            d = svc.memory.remember(HANDOFF_PREFIX + note.strip(), kind="thread", source=("claude", f"mcp-handoff:{_caller(ctx)}"))
            return f"Handoff {d.action}: {d.memory_id or '-'} (memory kind thread). {d.reason}".strip()
        rows = svc.db.conn.execute(
            "SELECT * FROM memories WHERE kind='thread' AND status='active' AND content LIKE ? ORDER BY created_at DESC LIMIT 5",
            (HANDOFF_PREFIX.strip() + "%",)).fetchall()
        return evidence("kbos-handoff", "\n".join(_memory_line(dict(r)) for r in rows))
