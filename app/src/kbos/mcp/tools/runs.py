"""MCP tools: dispatch, monitor, questions, answer, report, grade, teams, council, loop, feedback, lessons and other run tools.

Moved from mcp/__init__.py build_server unchanged (2026-11-11); build_server calls register()."""

from __future__ import annotations

from mcp.server.mcpserver import Context  # noqa: F401 - tool signatures name it; the SDK resolves hints from module globals


def register(tool, svc, _here, _away) -> None:  # noqa: C901 - one tool per nested function
    """Register this area's tools on the server (`tool` is mcp._traced; `_here` / `_away` scope by folder)."""
    from .. import Context, READ, WRITE, _caller, _j, _no_worker_note, evidence  # noqa: F401

    # ---------------- research runs ----------------

    @tool(annotations=WRITE)
    def dispatch(goal: str, spec: str = "", persona: str = "researcher", force: bool = False, specialist: str = "") -> str:
        """Start a background research run. With a spec (markdown) it is approved and planned now; without one the
        director drafts a spec first (which may wait for approval — see `questions`). Needs a running KBOS worker.
        A spec must be delegatable (a `**Done when:**` line, `## Constraints`, named questions, at most 4): otherwise it
        bounces with what is missing, unless force=true. specialist = a slug from the specialist catalog: every worker
        takes that lens (or name one per crew line as `[role @slug]`)."""
        from ...runtime.scheduler import create_run
        from ...runtime.schemas import delegatable
        missing = delegatable(spec) if spec and not force else []
        if missing:
            return "BOUNCE: the spec isn't ready to delegate. Missing:\n" + "\n".join(f"{i}. {m}" for i, m in enumerate(missing, 1))
        if specialist:
            from ...runtime.specialists import get
            if not get(svc.settings, specialist):
                return f"No specialist '{specialist}'. Known ones: see the Agents screen or `kbos agents list`."
            persona = "@" + specialist.lstrip("@")
        run = create_run(svc, goal=goal, spec=spec or None, persona=persona, approved=bool(spec))
        return (f"Queued run {run['id']} ({persona}): {goal[:120]}. "
                + ("Spec approved; tasks planned." if spec else "Director will draft a spec first.")
                + f" Follow it with monitor(run_id='{run['id']}')." + _no_worker_note())

    @tool(annotations=WRITE)
    def council(question: str, quick: bool = False, seats: str = "") -> str:
        """Convene the council on a hard decision: seats (strategy, customer, offer, attention, people, operations,
        money, devil's advocate, plus any private named lens) argue it over three rounds, then the Chair returns a
        scored verdict (GO / GO WITH CONDITIONS / RESHAPE / DON'T DO IT) and a decision record. Put the decision, the
        options, the numbers, the limits and what success looks like in `question`. quick = 4 seats, 2 rounds.
        seats = "offer,money" to pick them. Follow it with monitor(run_id=...)."""
        from ...runtime.council import create_council
        try:
            run = create_council(svc, question, quick=quick, seats=[k.strip() for k in seats.split(",") if k.strip()] or None)
        except ValueError as exc:
            return str(exc)
        return (f"Council {run['id']} convened ({'quick' if quick else 'full'}). The Chair may ask you to confirm the board "
                f"(see questions). Follow it with monitor(run_id='{run['id']}'); the verdict is the run's report.")

    @tool(annotations=WRITE)
    def loop(task: str, done: str, builder: str = "", judge: str = "", pass_score: int = 0, rounds: int = 0) -> str:
        """Run the KBOS Loop: a builder model drafts `task`, a DIFFERENT judge model grades it out of 100 against `done`
        (the bar, in your words) and sends its exact issues back, round after round, until it passes, the rounds run
        out, or it stops improving. builder/judge: "cheap", "default" or "provider/model". Every round is saved.
        Follow it with monitor(run_id=...); the final draft is the run's report and files/final.md."""
        from ...runtime.loop import LoopError, create_loop
        try:
            run = create_loop(svc, task, done, builder=builder or None, judge=judge or None,
                              pass_score=pass_score or None, max_rounds=rounds or None)
        except LoopError as exc:
            return str(exc)
        return f"Loop {run['id']} started. Follow it with monitor(run_id='{run['id']}')."

    @tool(annotations=WRITE)
    def feedback(answer_id: str, verdict: str, correction: str = "", ctx: Context | None = None) -> str:
        """Tell KBOS whether one of its stored answers (Ask screen or `kbos ask`; the id is shown with it) was right:
        verdict "good" or "bad", and for a bad one what the right answer is, in the owner's words. KBOS records the
        episode, learns which memories helped or hurt, and says which layer failed. Only when the owner says so."""
        from ...memory.episodic.feedback import FeedbackError, give
        try:
            r = give(svc, answer_id, verdict, correction or None,     # an AI tool's correction proposes; only you replace
                     source=("claude", f"mcp-correction:{_caller(ctx)}"))
        except FeedbackError as exc:
            return str(exc)
        return (f"Recorded {r['episode']['id']} ({r['episode']['outcome']})."
                + (f" What went wrong: {r['attribution']} — {r['fix']}" if r["attribution"] else ""))

    @tool(annotations=WRITE)
    def lesson_add(text: str, scope: str = "all", ctx: Context | None = None) -> str:
        """Propose a standing rule for the owner's agents. It waits for the owner's approval (`kbos lesson approve <id>`)
        before it reaches any worker's instructions. scope: "all", a role ("writer", "researcher", "loop"…),
        "team:<key>" or "specialist:<slug>". Only use it when the owner asks you to remember a rule for their agents."""
        from ...memory.procedural.lessons import LessonError, add
        try:
            x = add(svc.db.conn, text, scope, status="proposed", source=f"mcp:{_caller(ctx)}")
        except LessonError as exc:
            return str(exc)
        if x["status"] != "proposed":                    # the same rule already exists
            return f"Lesson {x['id']} is already {x['status']} for {x['scope']}: {x['text']}"
        return (f"Lesson {x['id']} proposed for {x['scope']}: {x['text']}. It waits for the owner: "
                f"kbos lesson approve {x['id']}")

    @tool(annotations=READ)
    def unknowns(include_closed: bool = False) -> str:
        """The owner's open research questions: each names the decision it affects, the evidence that would answer it,
        the cheapest test and a time limit. Check here before researching something for them, and answer one with
        unknown_answer when you have the evidence."""
        from ...memory.semantic import unknowns as U
        items = U.listing(svc.db.conn, None if include_closed else "open") + ([] if include_closed else U.listing(svc.db.conn, "later", limit=10))
        return "\n".join(f"{u['id']} [{u['status']}{' due ' + u['due_on'] if u['due_on'] else ''}] {u['question']}"
                         + (f" · decision {u['decision_id']}" if u["decision_id"] else "")
                         + (f" · evidence needed: {u['evidence_needed']}" if u["evidence_needed"] else "")
                         + (f" · test: {u['cheapest_test']}" if u["cheapest_test"] else "")
                         + (f" · {u['outcome']}: {u['finding'][:200]}" if u["outcome"] else "") for u in items) or "No open research questions."

    @tool(annotations=WRITE)
    def unknown_add(question: str, decision: str, evidence_needed: str = "", cheapest_test: str = "", due: str = "3d",
                    category: str = "technical") -> str:
        """Add a research question for the owner. decision: the decision it affects (a dec_… id, or the decision in
        words; one that affects no decision waits under "later"). due: YYYY-MM-DD or 3d / 2w. category: product,
        technical or design. Only when the owner asks you to track a question."""
        from ...memory.semantic import unknowns as U
        try:
            u = U.add(svc.memory, question, decision=decision, category=category, evidence=evidence_needed,
                      test=cheapest_test, due=due)
        except U.UnknownError as exc:
            return str(exc)
        return f"{u['id']} [{u['status']}] {u['question']}" + (f" ({u['note']})" if u["note"] else "")

    @tool(annotations=WRITE)
    def unknown_answer(unknown_id: str, finding: str, outcome: str, revisit_when: str = "", next_step: str = "",
                       done_when: str = "") -> str:
        """Close a research question with what you found. outcome: proceed, change or stop. It settles the decision it
        affects (the finding becomes its evidence) and, with next_step + done_when, adds the next step to the board.
        Only with real evidence, and only when the owner asks you to."""
        from ...memory.semantic import unknowns as U
        try:
            r = U.answer(svc.memory, unknown_id, finding, outcome, revisit_when=revisit_when, next_step=next_step,
                         done_when=done_when, board=svc.board)
        except (U.UnknownError, ValueError, KeyError) as exc:
            return str(exc)
        return (f"{unknown_id} answered ({outcome}). Decision {r['decision']['id']}: {r['decision']['conclusion'][:200]}"
                + (f" · board card {r['task']['id']}" if r["task"] else ""))

    @tool(annotations=READ)
    def past_work(about: str = "", limit: int = 5) -> str:
        """The owner's finished work like a description: what was delivered, when, and how each rubric judged it
        (empty: the newest). Use it before starting similar work, to reuse what passed and avoid what failed."""
        from ...memory.episodic import work
        items = work.similar(svc, about, limit=min(limit, 10)) if about.strip() else work.listing(svc.db.conn, limit=min(limit, 20))
        return evidence("kbos-past-work", "\n".join(
            f"{r['run_id']} {r['created_at'][:10]} [{r['outcome']}] {r['title']} · "
            + (", ".join(f"{v['rubric']} {'passed' if v['passed'] else 'failed'}" for v in r["verdicts"]) or "no rubrics")
            + (f"\n  {r['excerpt'][:300]}" if r.get("excerpt") else "") for r in items) or "No finished work like that yet.")

    @tool(annotations=READ)
    def owner_model() -> str:
        """How the owner works, as they approved it: preferences, voice, standing decisions and what they always check,
        each line with its evidence. Follow it; never add to it yourself (changes are proposed by `kbos reflect`)."""
        from ...memory.semantic import owner_model as OM
        return evidence("kbos-owner-model", OM.render(svc.db.conn))

    @tool(annotations=READ)
    def context_lab(lab_id: str = "") -> str:
        """Context Lab results: which context strategy (all documents, selected, selected + summary, KBOS's search,
        with or without the ICM folder) passed the owner's graded questions, at what token cost. Empty lab_id: the
        recent labs. The numbers are computed by code from saved trials; quote them, don't recompute or embellish."""
        from ...contextlab import runner
        if not lab_id:
            labs = runner.list_labs(svc.settings, limit=10)
            return "\n".join(f"{x['id']} {x['suite']} {x['state']} {x['done']}/{x['total']} best: "
                             f"{(x.get('best') or {}).get('strategy') or 'none passed'}" for x in labs) or "No labs yet."
        d = runner.lab_detail(svc.settings, lab_id)
        if not d or not d.get("report"):
            return f"No finished lab {lab_id}."
        rep, cfg = d["report"], d["config"]
        lines = [f"{cfg['title']} · {cfg['provider']}/{cfg['model']} · {rep['tasks']} task(s), {rep['trials']} trial(s)"]
        for s, v in rep["by_strategy"].items():
            lines.append(f"- {s}: passed {v['pass_rate'] if v['pass_rate'] is not None else '—'}, tokens in "
                         f"{v['tokens_in']}, ${v['cost_per_answer_usd']}/answer, bad citations {v['invalid_citations']}, "
                         f"infeasible {v['infeasible']}")
        best = rep.get("best")
        lines.append(f"Best: {best['strategy']}" if best else "Best: none passed")
        return "\n".join(lines + [rep.get("note", "")])

    @tool(annotations=READ)
    def vocabulary(term: str = "", scope: str = "global") -> str:
        """The owner's business vocabulary: the official name, type, definition, synonyms and named relationships of a
        term (look it up before writing about it, and use the official name). Empty term: list the active terms.
        scope: "global", "client:<name>" or "project:<name>"."""
        from ...vocab import VocabError, store
        try:
            if not term:
                return "\n".join(f"- {t['pref_label']} ({t['type']})" + (f": {', '.join(t['alt_labels'][:4])}" if t["alt_labels"] else "")
                                 for t in store.listing(svc.db.conn, scope, "active")) or "No terms in this scope yet."
            t = store.resolve(svc.db.conn, term, scope)
        except VocabError as exc:
            return str(exc)
        if not t:
            return f'"{term}" is not in the vocabulary for {scope}. Do not invent an official name for it.'
        rels = [f"{x['term']} {x['relation']} {x['target']}" for x in store.links_for(svc.db.conn, term_id=t["id"])
                if x["relation"] != "mentions"]
        return (f"{t['pref_label']} ({t['type']}, {t['scope']}): {t['definition'] or 'no definition yet'}\n"
                f"Synonyms: {', '.join(t['alt_labels']) or 'none'}" + ("\nRelationships: " + "; ".join(rels) if rels else ""))

    @tool(annotations=WRITE)
    def team_run(team: str, vars: str = "") -> str:
        """Launch a saved team (a swarm of specialist workers that each deliver files), e.g. team="seo-team",
        vars="topic=AI agents for plumbers; url=https://example.com". Leave team empty to list the teams and their vars.
        Follow it with monitor(run_id=...); the files are in the run's Files."""
        from ...runtime import teams
        if not team:
            return "\n".join(f"- {k}: {t.get('description', '')} (vars: {', '.join(teams.var_specs(t)) or 'none'})"
                             for k, t in teams.load(svc.settings).items()) or "No teams."
        pairs = dict(p.split("=", 1) for p in (x.strip() for x in vars.split(";")) if "=" in p)
        try:
            run = teams.launch(svc, team, {k.strip(): v.strip() for k, v in pairs.items()}, origin="an AI tool")
        except teams.TeamError as exc:
            return str(exc)
        return f"Team {team} launched as {run['id']}. Follow it with monitor(run_id='{run['id']}')."

    @tool(annotations=READ)
    async def council_ask(seat: str, question: str) -> str:
        """Ask one council seat for its card on a question (no scoring): stance, call, reasons, risk, what would change
        its mind. Seats: strategy, customer, offer, attention, people, operations, money, devils-advocate, or a lens."""
        from ...runtime.council import ask_seat
        try:
            c = await ask_seat(svc, seat, question)
        except KeyError:
            return f"No seat '{seat}'."
        why = "\n".join(f"- {w.get('point', '')}" for w in c.get("why", []))
        return (f"{c['name']}: {c['stance']} (ruin risk {c['ruin_risk']}, {c['door']} door)\n{c['call']}\n{why}\n"
                f"Risk: {c['risk']}\nWould change my mind: {c['change_mind']}")

    @tool(annotations=READ)
    def monitor(run_id: str = "", events: int = 15) -> str:
        """Status of one run (tasks + latest events), or the recent runs when run_id is empty."""
        from ...runtime.scheduler import list_runs, run_detail
        if not run_id:
            return _j([{k: r[k] for k in ("id", "status", "stage", "goal", "updated_at")} for r in list_runs(svc, limit=15)])
        run = run_detail(svc, run_id)
        if not run:
            return f"No run {run_id}."
        evs = [e for e in svc.events.since(run_id, 0, limit=2000) if e["type"] != "usage"][-events:]
        summary = {k: run[k] for k in ("id", "goal", "status", "stage", "tokens_used", "cost_usd", "error")}
        summary["tasks"] = [{k: t[k] for k in ("id", "role", "title", "status", "question", "error")} for t in run["tasks"]]
        log = "\n".join(f"{e['created_at'][11:19]} {e['type']:<9} {e['message']}" for e in evs)
        return _j(summary) + "\n" + evidence("kbos-run-events", log)

    @tool(annotations=READ)
    def questions(folder: str = "") -> str:
        """Everything waiting for the user: worker questions and pending approvals (spec review, accept report).
        folder: the folder the user works in (their cwd): only that project and general items. "all" or empty: every project."""
        c = svc.db.conn
        here = _here(folder)
        card = dict(c.execute("SELECT run_id, project FROM board_tasks WHERE run_id IS NOT NULL").fetchall()) if here else {}
        tasks = [dict(r) for r in c.execute(
            """SELECT t.run_id, t.id AS task_id, t.role, t.question, r.goal FROM tasks t JOIN runs r ON r.id=t.run_id
               WHERE t.status='awaiting_input' ORDER BY t.updated_at""")]
        approvals = [dict(r) for r in c.execute(
            "SELECT a.run_id, a.kind, a.created_at, r.goal FROM approvals a JOIN runs r ON r.id=a.run_id WHERE a.decision IS NULL ORDER BY a.created_at")]
        tasks = [t for t in tasks if not _away(card.get(t["run_id"]), here)]
        approvals = [x for x in approvals if not _away(card.get(x["run_id"]), here)]
        if not tasks and not approvals:
            return "Nothing is waiting for an answer."
        return evidence("kbos-questions", _j({"questions": tasks, "approvals": approvals}))

    @tool(annotations=WRITE)
    def answer(run_id: str, answer: str, task_id: str = "") -> str:
        """Answer a worker's question or a pending approval ('approve' / edited spec markdown / feedback / yes / no).
        On a finished run, the answer is feedback: the report is rewritten with it and re-verified."""
        from ...runtime.scheduler import answer_task, get_run, revise_run
        try:
            if not task_id and (get_run(svc, run_id) or {}).get("status") in ("done", "failed"):
                run = revise_run(svc, run_id, answer)
                return f"Revising run {run_id} with your feedback; run is now {run.get('status')}."
            run = answer_task(svc, run_id, answer, task_id=task_id or None)
        except (LookupError, ValueError) as exc:
            return f"Not answered: {exc}."
        return f"Answer recorded on run {run_id}{' task ' + task_id if task_id else ''}; run is now {run.get('status')}."

    @tool(annotations=READ)
    def report(run_id: str) -> str:
        """The final report of a run (markdown with sources), if one exists."""
        from ...runtime.scheduler import run_detail
        run = run_detail(svc, run_id)
        if not run:
            return f"No run {run_id}."
        rep = run.get("report")
        if not rep:
            return f"Run {run_id} has no report yet (status {run['status']}, stage {run['stage']})."
        return evidence("kbos-report", f"# {rep.get('title', run['goal'])}\n\n{rep.get('markdown', '')}")
