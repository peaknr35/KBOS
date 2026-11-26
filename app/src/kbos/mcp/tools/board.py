"""MCP tools: the shared board: board, board_add, board_move, board_comment, board_claim, board_next, spec_start.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import READ, WRITE, evidence  # noqa: F401

    # ---------------- shared board ----------------
    # author = who is acting: "claude-code" (default: you as an agent) or "you" only when the user asked for it themself.
    # Agents can't start other agents unless [board] agents_may_dispatch; the user's move to Next is the go signal.

    def _card_line(c: dict) -> str:
        return (f"{c['id']}  [{c['status']}]  {c['title']}" + (f"  → {c['assignee']}" if c.get("assignee") else "")
                + (f"  ({', '.join(c['labels'])})" if c["labels"] else "") + (f"  run {c['run_id']}" if c.get("run_id") else ""))

    def _board_do(fn, *a, **k) -> str:
        from ...board import BoardError
        try:
            c = fn(*a, **k)
        except BoardError as exc:
            return f"Not done: {exc}"
        if c is None:
            return "Nothing is waiting for you."
        return evidence("kbos-board-card", _card_line(c) + "\n\n" + (c.get("brief") or "") + "\n\n" + "\n".join(
            f"- {x['author'] or 'kbos'} ({x['kind']}): {x['body']}" for x in c.get("comments", [])[-8:]))

    @tool(annotations=READ)
    def board(status: str = "", person: str = "", folder: str = "") -> str:
        """The shared board (Inbox → Next → Doing → Waiting → Done) for people and agents. Filter by status or person.
        folder: the folder the user works in (their cwd): only that project and general items. "all" or empty: every project."""
        here = _here(folder)
        cards = [c for c in svc.board.list(status=status or None, person=person or None) if not _away(c.get("project"), here)]
        return evidence("kbos-board", "\n".join(_card_line(c) for c in cards) or "The board is empty.")

    @tool(annotations=WRITE)
    def board_add(title: str, brief: str = "", done_when: str = "", assignee: str = "", agent_ready: bool = False,
                  status: str = "inbox", deliverable: str = "report", rubrics: list[str] | None = None,
                  author: str = "claude-code") -> str:
        """Add a card. Brief: what and why; bullets = questions; a 'Constraints:' line then bullets. done_when: testable.
        deliverable: report | brief | table | presentation | decision (drafts a decision record) | recap (meeting notes).
        rubrics: factory/rubrics names the result is graded against (voice, principles, completeness, publish-safety).
        agent_ready + status 'next' + an agent assignee (or none) starts a KBOS run, if the author may start agents."""
        return _board_do(svc.board.add, title, brief=brief, done_when=done_when, assignee=assignee or None, by=author,
                         labels=["agent-ready"] if agent_ready else [], status=status, deliverable=deliverable, rubrics=rubrics or [])

    @tool(annotations=READ)
    def board_context(card_id: str) -> str:
        """Everything KBOS knows about a card: related notes, memories, wiki pages, decisions, other cards, past runs."""
        from ...board import BoardError
        try:
            ctx = svc.board.context(card_id)
        except BoardError as exc:
            return f"Not found: {exc}"
        parts = [f"Project: {ctx['project'] or '(none)'}"]
        for key, fmt in (("notes", lambda n: f"{n['title']}: {n['snippet']}"), ("wiki", lambda n: n["title"]),
                         ("memories", lambda m: f"({m['kind']}) {m['content']}"),
                         ("decisions", lambda d: f"{d['id']} [{d['status']}] {d['title']}: {d['conclusion']}"),
                         ("cards", lambda c: f"{c['id']} [{c['status']}] {c['title']}"), ("runs", lambda r: f"{r['id']} {r['goal'][:120]}")):
            if ctx[key]:
                parts.append(f"\n{key.capitalize()}:\n" + "\n".join("- " + fmt(x) for x in ctx[key]))
        return evidence("kbos-board-context", "\n".join(parts))

    @tool(annotations=WRITE)
    def board_move(card_id: str, status: str, author: str = "claude-code") -> str:
        """Move a card: inbox | next | doing | waiting | done."""
        return _board_do(svc.board.move, card_id, status, by=author)

    @tool(annotations=WRITE)
    def board_comment(card_id: str, body: str, author: str = "claude-code") -> str:
        """Comment on a card (progress, result, a question). From "you" on a card whose run finished, it revises the run."""
        return _board_do(svc.board.comment, card_id, body, by=author)

    @tool(annotations=WRITE)
    def board_claim(agent: str = "claude-code") -> str:
        """Pick up the oldest Next + agent-ready card assigned to this agent (moves it to Doing). Work it, comment, then
        board_move it to done (or waiting with a question)."""
        return _board_do(svc.board.claim, agent)

    @tool(annotations=READ)
    def board_next(person: str = "") -> str:
        """What to work on now: the first card in Next (else Inbox) that no unfinished card blocks."""
        return _board_do(svc.board.next, person=person or None)

    @tool(annotations=WRITE)
    async def spec_start(idea: str, project: str = "", finish: bool = True) -> str:
        """Turn an idea into data/specs/<id>/: constitution, spec, plan and a task list with dependencies and 1-10
        complexity (finish=False stops after the constitution so you can edit it). Then `kbos spec board <id>`."""
        from ...runtime import spec as S
        try:
            m = S.start(svc, idea, project=project)
            if finish:
                m = await S.advance(svc, m["id"], all_stages=True)
        except S.SpecError as exc:
            return f"Not done: {exc}"
        lines = [f"{m['id']}  folder {m['folder']}  stages: {', '.join(m['stages_done'])}"]
        lines += [f"{t['key']} [{t['complexity']}/10]{' SPLIT' if t['split'] else ''} {t['title']}"
                  + (f" (after {', '.join(t['depends_on'])})" if t["depends_on"] else "") for t in m.get("tasks") or []]
        return evidence("kbos-spec", "\n".join(lines))

    @tool(annotations=WRITE)
    def security_audit(folder: str, rule: str = "") -> str:
        """Static security scan of a project folder (secrets, eval/exec, shell=True, unsafe yaml/pickle, SQL from
        f-strings, TLS checks turned off, raw HTML, paths from request input). Secrets come back masked. Saves a report."""
        from ...security import audit as A
        if A.private_target(folder):
            return "Not done: that folder is KBOS's private data or outside material; audit a project folder instead."
        try:
            found = A.scan(folder, only=rule or None)
        except FileNotFoundError as exc:
            return f"Not done: {exc}"
        d = A.report(svc, folder, found)
        return evidence("kbos-security", f"{len(found)} finding(s) · report {d / 'security.md'}\n" + "\n".join(
            f"[{f.severity}] {f.rule} {f.path}:{f.line} ({f.id}) {f.snippet[:140]} | fix: {f.fix}" for f in found[:40]))

    @tool(annotations=READ)
    def connectors() -> str:
        """What KBOS is connected to: each connector (MCP server) with its tools, resources and status, plus what KBOS
        may do on this computer. Connector tools are used by KBOS's own agents (dispatch / board), not called directly here."""
        from ...connectors import status
        rows = status(svc.settings)
        lines = [f"Computer access: {svc.settings.computer.access}"]
        lines += [f"- {r['name']} ({r['transport']}): {r['tools']} tools ({r['read_only_tools']} read-only), {r['resources']} resources"
                  + (" · syncs into knowledge" if r["sync"] else "") + (f" · {r['blocked'] or r['error']}" if r["blocked"] or r["error"] else "")
                  for r in rows] or ["- no connectors yet (kbos connect import / add)"]
        return evidence("kbos-connectors", "\n".join(lines))

    @tool(annotations=READ)
    async def grade(rubric: str, run_id: str = "", text: str = "") -> str:
        """Grade a deliverable against a rubric in factory/rubrics/ (task-definition, completeness, principles, voice,
        publish-safety): a run's latest report, or the text given. Returns the rubric's verdict (PASS/FAIL, HOLD, ...)."""
        from ...runtime import rubrics
        try:
            body = rubrics.run_report(svc, run_id) if run_id else text
            if not body.strip():
                return "Nothing to grade: give run_id or text."
            return evidence("kbos-grade", await rubrics.grade(svc, rubric, body, run_id=run_id or None))
        except (KeyError, LookupError) as exc:
            return f"Not graded: {exc}"
