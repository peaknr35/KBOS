"""`kbos` commands: brainstorm, spec, secure, debt, design, dispatch, agents, council, monitor, runs, teams, update, answer, revise, loop, lessons, Context Lab, vocabulary, unknowns, skills, reflect, work, blueprint, goal.

Moved from cli/main.py unchanged (2026-11-11). main.py builds the parser and re-exports these."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from ...logging_setup import setup_logging
from .admin import _card_line  # noqa: F401


def _svc():
    """The services, looked up in main at call time (tests replace `kbos.cli.main._svc`)."""
    from .. import main
    return main._svc()


def cmd_brainstorm(a):
    from ...runtime.director import brainstorm
    svc = _svc()
    spec = asyncio.run(brainstorm(svc, a.idea, provider=a.provider))
    path = a.out or "spec.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(spec)
    print(spec)
    print(f"\nSaved to {path}. Edit it, then: kbos dispatch {path}")


def cmd_spec(a):
    from ...runtime import spec as S
    svc = _svc()
    w = a.words
    try:
        if not w or w[0] == "list":
            items = S.listing(svc)
            for m in items:
                print(f"{m['id']}  {'/'.join(m['stages_done']) or '-':<32} {m['idea'][:70]}")
            if not items:
                print('No specs yet: kbos spec "what you want built"')
            return
        if w[0] in ("show", "next", "split", "board"):
            if len(w) < 2:
                sys.exit(f"usage: kbos spec {w[0]} <spec id>" + (" <task key>" if w[0] == "split" else ""))
            sid = w[1]
            if w[0] == "next":
                m = asyncio.run(S.advance(svc, sid, provider=a.provider, all_stages=a.all))
            elif w[0] == "split":
                if len(w) < 3:
                    sys.exit("usage: kbos spec split <spec id> <task key>")
                m = asyncio.run(S.split(svc, sid, w[2], provider=a.provider))
            elif w[0] == "board":
                cards = S.to_board(svc, sid, agent=a.agent)
                print(f"{len(cards)} cards on the board; the ones with nothing to wait for are in Next:")
                for c in cards:
                    print("  " + _card_line(c))
                return
            else:
                m = S.status(svc, sid)
        else:
            m = S.start(svc, " ".join(w), project=a.project or "")
            if a.all:
                m = asyncio.run(S.advance(svc, m["id"], provider=a.provider, all_stages=True))
    except S.SpecError as e:
        sys.exit(str(e))
    print(f"{m['id']}  {m['idea'][:90]}\nFolder: {m['folder']}")
    for st in S.STAGES:
        print(f"  {'✓' if st in m['stages_done'] else '·'} {S.FILES[st]}")
    for t in m.get("tasks") or []:
        deps = f"  after {', '.join(t['depends_on'])}" if t["depends_on"] else ""
        print(f"    {t['key']:<6} [{t['complexity']}/10]{' SPLIT THIS' if t['split'] else ''}  {t['title'][:70]}{deps}")
    if m["next_stage"]:
        print(f"\nEdit any file above, then: kbos spec next {m['id']}   (writes {S.FILES[m['next_stage']]}; --all to finish)")
    else:
        print(f"\nReady: kbos spec board {m['id']} [--agent coder]   (cards wait for the cards they depend on)")


def cmd_secure(a):
    from ...config import secret
    if a.action in ("encrypt-db", "decrypt-db"):          # encryption at rest (M62): before opening the database
        from ...config import load_settings
        from ...storage import encrypt as E
        from ...storage.db import DB_KEY_ENV, DatabaseLocked
        s = load_settings()
        try:
            r = (E.encrypt if a.action == "encrypt-db" else E.decrypt)(s.db_path, secret(DB_KEY_ENV))
        except DatabaseLocked as exc:
            sys.exit(str(exc))
        except PermissionError:
            sys.exit("the database is in use: stop KBOS (and any `kbos mcp`) first, then run this again")
        if a.action == "encrypt-db":
            print(f"encrypted {r['rows']:,} rows in {r['tables']} tables (row counts checked). KBOS now needs {DB_KEY_ENV}.")
            print(f"A plain copy was kept at {r['plain_copy']}: delete it once KBOS starts fine (it is NOT encrypted).")
        else:
            print(f"decrypted {r['rows']:,} rows in {r['tables']} tables. Remove {DB_KEY_ENV} from .env.")
            print(f"The encrypted copy is at {r['encrypted_copy']}.")
        return
    from ...security import audit as A
    svc = _svc()
    if a.action == "probe":
        from ...security.probe import ProbeError, probe
        base = a.target or f"http://127.0.0.1:{svc.settings.server.port}"
        try:
            found, stats = probe(base, secret(svc.settings.server.api_token_env) or None)
        except ProbeError as e:
            sys.exit(str(e))
        d = A.report(svc, base, found, kind="probe", extra=stats)
        print(f"Probed {base}: {stats['routes']} routes, {stats['protected_gets']} protected GETs tried without a token "
              f"({stats['requests']} requests, GET only)")
    else:
        folder = a.target or "."
        try:
            found = A.scan(folder, only=a.rule)
        except FileNotFoundError as e:
            sys.exit(str(e))
        if a.variants:
            seed = next((f for f in found if f.id == a.variants), None)
            if not seed:
                sys.exit(f"no finding {a.variants} in {folder} (run kbos secure audit {folder} first and copy its id)")
            found = [seed] + A.variants(folder, seed)
            print(f"{len(found) - 1} variant(s) with the same shape as {seed.id} ({A.shape(seed.snippet)}):")
        if a.triage:
            found = asyncio.run(A.triage(svc, folder, found))
        d = A.report(svc, folder, found, kind="audit")
    for f in found[: a.limit]:
        print(f"  [{f.severity:<6}] {f.rule:<20} {f.path}{':' + str(f.line) if f.line else ''}  ({f.id})")
        print(f"           {f.snippet[:150]}")
        if f.verdict:
            print(f"           triage: {f.verdict}")
    counts = {s: sum(f.severity == s for f in found) for s in ("high", "medium", "low")}
    print(f"\n{counts['high']} high · {counts['medium']} medium · {counts['low']} low"
          + (f" (showing {a.limit})" if len(found) > a.limit else "") + f"\nReport: {d / 'security.md'}")


def cmd_debt(a):
    from ...runtime import debt as D
    conn = _svc().db.conn
    if a.action == "resolve":
        if not a.id:
            sys.exit("usage: kbos debt resolve <debt id>")
        print("Paid back." if D.resolve(conn, a.id) else f"No open debt {a.id}.")
        return
    if a.action == "add":
        d = D.add(conn, a.id or "", a.path or "")
        print(f"{d['id']}  noted")
        return
    items = D.listing(conn, open_only=not a.all)
    for d in items:
        where = f"  {d['path']}" if d["path"] else ""
        print(f"{d['id']}  {d['created_at'][:10]}{'  PAID' if d['resolved_at'] else ''}{where}" + "\n    " + d["note"])
    print(f"{len(items)} {'shortcut' if len(items) == 1 else 'shortcuts'}" + ("" if a.all else " open")
          + ("" if items else ": nothing owed"))


def cmd_design(a):
    from pathlib import Path

    from ...runtime.designcheck import check_tree
    found = check_tree(Path(a.path), advice=a.advice)
    n = 0
    for f, probs in found.items():
        for p in probs:
            n += 1
            if n <= a.limit:
                print(f"{f}:{p.split(':', 2)[1]}  {p.split(': ', 1)[1]}")
    blocking = sum(1 for v in found.values() for p in v if "[raw-hex]" not in p)
    print(f"\n{blocking} problem(s) the design gate blocks" + (f", {n - blocking} advice" if a.advice else "")
          + f" in {len(found)} file(s)" + (f" (showing {a.limit})" if n > a.limit else ""))


def cmd_dispatch(a):
    from ...runtime.scheduler import create_run
    svc = _svc()
    from ...runtime.schemas import delegatable
    with open(a.spec, encoding="utf-8") as f:
        spec = f.read()
    missing = [] if a.force else delegatable(spec)
    if missing:
        print("BOUNCE: this spec isn't ready to delegate. Missing:")
        for i, m in enumerate(missing, 1):
            print(f"  {i}. {m}")
        print(f"Edit {a.spec} and dispatch again (or --force to send it as is).")
        sys.exit(2)
    persona = a.persona
    if a.specialist:
        from ...runtime.specialists import get
        if not get(svc.settings, a.specialist):
            sys.exit(f"no specialist '{a.specialist}' (kbos agents list)")
        persona = "@" + a.specialist.lstrip("@")
    run = create_run(svc, goal=a.goal or spec.splitlines()[0].lstrip("# ").strip(), spec=spec,
                     persona=persona, provider=a.provider, approved=True, budget_tokens=a.budget, model=a.model)
    print(f"queued {run['id']}  ->  kbos monitor {run['id']}   (needs a running `kbos worker`)")


def cmd_agents(a):
    from ...config import load_settings
    from ...runtime import specialists as sp
    s = load_settings()
    if a.action == "import":
        if not a.target:
            sys.exit("usage: kbos agents import <folder>")
        r = sp.import_folder(s, a.target)
        print(f"{r['added']} added, {r['updated']} updated, {r['total']} imported in all"
              + (f" (licence file: {r['licence']} — keep its terms if you share them)" if r["licence"] else "")
              + "\nThey live in data/specialists/ (private). Star the ones you use: kbos agents star <slug>")
        return
    if a.action in ("star", "unstar"):
        try:
            sp.set_star(s, a.target or "", a.action == "star")
        except KeyError:
            sys.exit(f"kbos: no specialist {a.target} (kbos agents list --all)")
        print(f"{a.action}red {a.target}")
        return
    if a.action == "set":
        sp.set_role(s, a.target or "", a.role or "")
        print(f"{a.target} now works as a {a.role}")
        return
    items = sp.catalog(s)
    if a.search:
        q = a.search.lower()
        items = [x for x in items if q in f"{x['name']} {x['description']}".lower()]
    elif not a.all:
        items = [x for x in items if x["starred"]] or items[:20]
    for x in items:
        print(f"{'★' if x['starred'] else ' '} @{x['slug']:<32} {x['role']:<10} {x['division']:<18} {x['description'][:70]}")
    total = len(sp.catalog(s))
    print(f"\n{len(items)} shown of {total}. --all for every one, --search <word> to find one.")


def cmd_council(a):
    from ...runtime import council
    words = a.words or []
    svc = _svc()
    s = svc.settings
    seats = council.load_seats(s)
    if words[:1] == ["board"]:
        if a.mode or a.default:
            council.save_roster(s, board=a.mode, default=[k.strip() for k in a.default.split(",")] if a.default else None)
        r = council.roster(s)
        for k, seat in seats.items():
            star = "●" if k in r["default"] else " "
            print(f"{star} {k:<18} {seat['name']:<26} {seat['pillar']:<34} {'(simulation)' if seat['kind'] == 'lens' else ''}")
        print({"ask": "\nThe Chair recommends a board for each decision and asks you.",
               "auto": "\nThe Chair picks the board for each decision without asking.",
               "default": "\nEvery council seats your default board (●)."}[r["board"]]
              + "  Change: kbos council board --mode ask|auto|default --default offer,money,...")
        return
    if words[:1] == ["lens"]:
        sub = words[1] if len(words) > 1 else "list"
        if sub == "add":
            name = " ".join(words[2:]).strip()
            if not (name and a.pillar and a.question):
                sys.exit('usage: kbos council lens add <name> --pillar "..." --question "..." [--collection c] [--voice "..."]')
            d = council.add_lens(s, name, a.pillar, a.question, collection=a.collection or "", voice=a.voice or "")
            print(f"added lens {d['key']} (a simulation built from public work). Import their sources into a collection and set "
                  f"--collection so quotes can be checked. Seat it with --seats {d['key']}.")
        elif sub == "remove":
            council.remove_lens(s, words[2] if len(words) > 2 else "")
            print("removed")
        else:
            lenses = [x for x in seats.values() if x["kind"] == "lens"]
            print("\n".join(f"{x['key']:<20} {x['name']:<28} {x['pillar']}  [collection: {x.get('collection') or 'none'}]"
                            for x in lenses) or "no named lenses yet (kbos council lens add <name> --pillar ... --question ...)")
        return
    if words[:1] == ["ask"]:
        if len(words) < 3:
            sys.exit("usage: kbos council ask <seat> <question>")
        if words[1] not in seats:
            sys.exit(f"kbos: no seat {words[1]} (kbos council board lists them)")
        c = asyncio.run(council.ask_seat(svc, words[1], " ".join(words[2:]), provider=a.provider))
        print(f"{c['name']}: {c['stance']} · ruin {c['ruin_risk']} · {c['door']} door\n\n{c['call']}")
        for w in c.get("why", []):
            print(f"- {w.get('point', '')}" + (f" [{w['cite']}]" if w.get("cite") and w["cite"] != "reasoning" else ""))
        print(f"\nRisk: {c['risk']}\nWould change my mind: {c['change_mind']}\nThis week: {c['this_week']}\nQuestion for you: {c['question']}")
        return
    question = " ".join(words).strip()
    if len(question) < 10:
        sys.exit('usage: kbos council "<your decision, options, numbers, limits, what success looks like>" [--quick] [--seats a,b] [--all]')
    if a.ship:
        a.seats = ",".join(council.SHIP_SEATS)
    run = council.create_council(svc, question, quick=a.quick, seats=[k.strip() for k in a.seats.split(",")] if a.seats else None,
                                 everyone=a.all, provider=a.provider)
    mode = "quick: 4 seats, 2 rounds" if a.quick else "full: 5-7 seats, 3 rounds"
    print(f"council {run['id']} convened ({mode}, budget {run['budget_tokens']:,} tokens)\n"
          f"  follow it: kbos monitor {run['id']}   ·   dashboard: Council screen   ·   answer the Chair: kbos answer {run['id']} \"yes\"")


def cmd_monitor(a):
    from ...runtime.monitor import monitor
    monitor(_svc(), a.run_id, follow=not a.no_follow)


def cmd_runs(a):
    from ...runtime.scheduler import list_runs
    if a.archive:
        print(f"archived to {_archive_run(_svc(), a.archive)}")
        return
    for r in list_runs(_svc(), limit=a.limit):
        print(f"{r['id']}  {r['status']:<15} {r['stage']:<13} {r['goal'][:70]}")


def _archive_run(svc, run_id: str):
    """A run's delivered files as one dated zip in data/runs/archive/ (the files stay where they are)."""
    import zipfile
    from pathlib import Path

    from ...runtime.scheduler import get_run
    from ...runtime.teams import team_of
    run = get_run(svc, run_id)
    if not run:
        sys.exit(f"no run {run_id}")
    base = Path(svc.settings.data_dir) / "runs" / run_id / "files"
    files = [f for f in base.rglob("*") if f.is_file() and f.name != "work.sqlite"] if base.is_dir() else []
    if not files:
        sys.exit(f"{run_id} has no delivered files")
    dest = Path(svc.settings.data_dir) / "runs" / "archive" /         f"{run['created_at'][:10]}-{team_of(run) or run['kind']}-{run_id}.zip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(base).as_posix())
    return dest


def cmd_team(a):
    from ...config import load_settings
    from ...runtime import teams
    svc = _svc() if a.action in ("run", "schedule") else None
    s = svc.settings if svc else load_settings()
    try:
        if a.action == "list":
            for key, t in teams.load(s).items():
                sched = teams.schedules(s).get(key)
                print(f"{key:<20} {len(t.get('seats') or []):>2} seats  {t['source']:<5}  {t.get('description', '')[:70]}"
                      + (f"  [every {sched['when']}]" if sched else ""))
        elif a.action == "show":
            info = teams.summary(s, teams.get(s, a.key))
            print(f"{info['name']} ({info['key']}, {info['source']}): {info['description']}")
            for n, v in info["vars"].items():
                print(f"  --var {n}=…  {v['help']}")
            for seat in info["seats"]:
                sp = f" @{seat['specialist']}" if seat["specialist"] else ""
                print(f"  - {seat['label']} [{seat['role']}{sp}] model={seat['model'] or 'default'} -> {', '.join(seat['outputs'])}")
        elif a.action == "run":
            run = teams.launch(svc, a.key, _vars(a.var), provider=a.provider, budget=a.budget)
            print(f"queued {run['id']}  ->  kbos monitor {run['id']}   (files: data/runs/{run['id']}/files/)")
        elif a.action == "new" and a.from_run:
            print(f"wrote {teams.team_from_run(_svc(), a.key, a.from_run)} — add {{vars}} to its mission, then: "
                  f"kbos team run {a.key}")
        elif a.action == "new":
            print(f"wrote {teams.new_team(s, a.key, a.base)} — edit it, then: kbos team run {a.key} --var topic=…")
        elif a.action == "schedule":
            if a.off:
                teams.set_schedule(s, a.key, None)
                print(f"{a.key}: schedule removed")
            elif not a.when:
                for key, v in teams.schedules(s).items():
                    print(f"{key:<20} every {v['when']:<14} last {v.get('last_run', '')[:16]}  {v.get('last_run_id', '')}")
            else:
                v = teams.set_schedule(s, a.key, a.when, _vars(a.var))
                print(f"{a.key}: every {v['when']} (from now on; runs need `kbos up` running)")
                if not (s.budget.daily_usd or s.budget.daily_tokens):
                    print("  tip: set [budget] daily_usd in settings.toml so a scheduled team can't overspend")
    except teams.TeamError as exc:
        sys.exit(str(exc))


def _vars(items) -> dict:
    out = {}
    for item in items or []:
        if "=" not in item:
            sys.exit(f"--var takes name=value, got {item!r}")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def cmd_update(a):
    from ...config import load_settings
    from ..update import run_update
    sys.exit(run_update(a, load_settings()))


def cmd_answer(a):
    from ...runtime.scheduler import answer_task
    answer_task(_svc(), a.run_id, a.answer, task_id=a.task)
    print("answered")


def cmd_revise(a):
    from ...runtime.scheduler import revise_run
    run = revise_run(_svc(), a.run_id, a.feedback, keep=a.keep)
    print(f"revising {a.run_id} ({run['status']})  ->  kbos monitor {a.run_id}   (needs a running `kbos worker`)"
          + ("\nkept as a lesson: the next runs it applies to start from it (kbos lesson list)" if a.keep else ""))


def cmd_loop(a):
    from ...runtime import loop
    svc = _svc()
    if not a.task:
        for r in svc.db.conn.execute("SELECT id, status, goal, cost_usd FROM runs WHERE kind='loop' "
                                     "ORDER BY created_at DESC LIMIT 15"):
            print(f"{r[0]}  {r[1]:<10} ${r[3] or 0:.3f}  {r[2][:70]}")
        return
    if not a.done:
        sys.exit('say what "done" means: kbos loop "<task>" --done "<the bar the judge grades against>"')
    try:
        run = loop.create_loop(svc, " ".join(a.task), a.done, builder=a.builder, judge=a.judge, pass_score=a.pass_score,
                               max_rounds=a.rounds, budget=a.budget)
    except loop.LoopError as exc:
        sys.exit(str(exc))
    p = loop.detail(svc, run["id"])["params"]
    print(f"queued {run['id']}: builder {p['builder']}, judge {p['judge']}, pass at {p['pass_score']}, "
          f"up to {p['max_rounds']} rounds  ->  kbos monitor {run['id']}  (files: data/runs/{run['id']}/files/)")


def cmd_lesson(a):
    from ...memory.procedural import lessons as L
    conn = _svc().db.conn
    try:
        if a.action == "add":
            x = L.add(conn, " ".join(a.words), a.scope)
            print(f"{x['id']}  active for {x['scope']}: {x['text']}")
        elif a.action in ("approve", "retire", "edit"):
            if not a.words:
                sys.exit(f"usage: kbos lesson {a.action} <id>" + (' "new text"' if a.action == "edit" else ""))
            status = {"approve": "active", "retire": "retired", "edit": "active"}[a.action]
            x = L.set_status(conn, a.words[0], status, " ".join(a.words[1:]) or None)
            print(f"{x['id']}  {x['status']}: {x['text']}")
        elif a.action == "review":
            items = L.to_review(conn)
            for x in items:
                why = "proposed by KBOS" if x["status"] == "proposed" else f"unused since {(x['last_used'] or x['created_at'])[:10]}"
                print(f"{x['id']}  [{why}] {x['scope']}: {x['text']}")
            print(f"{len(items)} to review: kbos lesson approve|retire|edit <id>" if items else "Nothing to review.")
        else:
            for x in L.listing(conn, "lesson", None if a.all else "active"):
                print(f"{x['id']}  {x['status']:<8} {x['scope']:<22} used {x['uses']:>3}x  {x['text'][:90]}")
    except L.LessonError as exc:
        sys.exit(str(exc))


def cmd_contextlab(a):
    """Context Lab (contextlab/, M34): the same question under different context strategies, measured and graded by code."""
    import asyncio
    from pathlib import Path

    from ...contextlab import LabError, corpus, report, runner
    svc = _svc()
    split = lambda v: [x.strip() for x in v.split(",") if x.strip()] if v else None  # noqa: E731
    try:
        if a.action == "suites":
            for s in corpus.list_suites(svc.settings.paths.data_dir):
                print(f"{s['name']:<18} {s['tasks']} task(s){' · contracts' if s['contracts'] else ''} · {s['source']}  {s['title']}")
            return
        if a.action == "list":
            for r in runner.list_labs(svc.settings):
                best = (r.get("best") or {}).get("strategy") or "—"
                print(f"{r['id']}  {r['suite']:<18} {r['state']:<8} {r['done']}/{r['total']}  best: {best}  {r['started_at']}")
            return
        if a.action == "report":
            if not a.target:
                sys.exit("kbos contextlab report <ctx id>")
            d = runner.lab_detail(svc.settings, a.target)
            if not d:
                sys.exit(f"no lab {a.target}")
            if a.csv:
                Path(a.csv).write_text(report.to_csv(d["results"]), encoding="utf-8")
                print(f"wrote {a.csv}")
            if a.md:
                Path(a.md).write_text(report.to_markdown(d), encoding="utf-8")
                print(f"wrote {a.md}")
            if not (a.csv or a.md):
                _print_lab(d["config"], d.get("report") or {})
            return
        if not a.target:
            sys.exit(f"kbos contextlab {a.action} <suite | project:<name>>")
        if a.target.startswith("project:"):
            exp = runner.load_experiment(svc, project=a.target.split(":", 1)[1], tasks_file=a.tasks)
        else:
            exp = runner.load_experiment(svc, suite=a.target)
        if a.action == "preview":
            task = a.task or exp["tasks"][0]["id"]
            for p in runner.preview(svc, exp, task, split(a.strategies), (split(a.perturbations) or ["none"])[0], a.provider):
                print(f"\n=== {p['strategy']}  ·  {len(p['documents'])} document(s)  ·  ~{p['estimated_tokens']} tokens")
                print(json.dumps({"documents": p["documents"], "summary_of": p["summary_sources"]}, ensure_ascii=False))
                if a.full:
                    print("--- system ---\n" + p["system"] + "\n--- user ---\n" + p["user"])
            return
        p = runner.plan(exp, split(a.strategies), split(a.perturbations), a.repeats, split(a.task))
        print(f"{exp['title']}: {len(p['tasks'])} task(s) × {len(p['perturbations'])} perturbation(s) × "
              f"{len(p['strategies'])} strateg{'y' if len(p['strategies']) == 1 else 'ies'} × {p['repeats']} = "
              f"{p['trials']} answering request(s), plus summaries")
        done = asyncio.run(runner.run(svc, exp, strategies_=split(a.strategies), perturbations=split(a.perturbations),
                                      repeats=a.repeats, provider=a.provider, model=a.model, budget_tokens=a.budget,
                                      fresh_summary=a.fresh_summary, seed=a.seed, only_tasks=split(a.task),
                                      progress=lambda n, t, r: print(f"  {n}/{t} {r['strategy']:<20} {r['task']:<22} "
                                                                     f"{r['status']}{' ✓' if (r.get('grade') or {}).get('passed') else ''}")))
        d = runner.lab_detail(svc.settings, done["id"])
        _print_lab(d["config"], done["report"])
        print(f"\nSaved to {done['dir']}  ·  kbos contextlab report {done['id']} --html report.html")
    except LabError as exc:
        sys.exit(str(exc))


def _print_lab(cfg: dict, rep: dict) -> None:
    print(f"\n{cfg['title']}  ({cfg['id']}, {cfg['provider']}/{cfg['model']}, suite sha {cfg['suite_sha256'][:12]})")
    print(f"{'strategy':<22}{'passed':>8}{'facts':>8}{'tokens in':>11}{'$/answer':>11}{'ms':>8}{'bad cites':>11}{'infeasible':>12}")
    for s, v in (rep.get("by_strategy") or {}).items():
        pct = lambda x: "—" if x is None else f"{x:.0%}"  # noqa: E731
        cost = "—" if v["cost_per_answer_usd"] is None else f"{v['cost_per_answer_usd']:.4f}"
        ms = round(v["latency_ms"]) if v["latency_ms"] else "—"
        tok = round(v["tokens_in"]) if v["tokens_in"] else "—"
        print(f"{s:<22}{pct(v['pass_rate']):>8}{pct(v['facts_accuracy']):>8}{tok:>11}"
              f"{cost:>11}{ms:>8}"
              f"{v['invalid_citations']:>11}{v['infeasible']:>12}")
    best = rep.get("best")
    print(f"best: {best['strategy']} ({best['pass_rate']:.0%})" + (f", tied with {', '.join(best['tied_with'])}" if best and best["tied_with"] else "")
          if best else "best: none passed")
    if rep.get("note"):
        print(rep["note"])


def cmd_vocab(a):
    """The business vocabulary (vocab/, M31): official terms with synonyms, per scope."""
    from pathlib import Path

    import yaml

    from ...vocab import VocabError, store, tagger
    svc = _svc()
    conn = svc.db.conn
    w = a.words
    try:
        if a.action == "add":
            if not w:
                sys.exit('usage: kbos vocab add "Official Name" --type business-process --alt "synonym, other" --scope client:acme')
            t = store.add(conn, " ".join(w), a.type or "concept", a.scope, alt_labels=[x.strip() for x in (a.alt or "").split(",") if x.strip()],
                          definition=a.definition)
            n = tagger.retag_term(conn, svc.settings, t["id"])
            print(f"{t['id']}  {t['pref_label']} ({t['type']}, {t['scope']})  synonyms: {', '.join(t['alt_labels']) or '-'}  "
                  f"tagged {n} documents")
        elif a.action == "import":
            if not w:
                sys.exit("usage: kbos vocab import glossary.yaml [--scope client:acme]")
            r = store.import_glossary(conn, yaml.safe_load(Path(w[0]).read_text(encoding="utf-8")) or {},
                                      a.scope if a.scope != "global" else None)
            tagged = sum(tagger.retag_term(conn, svc.settings, t["id"]) for t in store.listing(conn, scope=r["scope"], status="active"))
            print(f"{r['terms']} terms into {r['scope']}, {tagged} document tags")
            for x in r["refused"]:
                print(f"  refused {x['term']}: {x['why']}")
        elif a.action == "export":
            text = yaml.safe_dump(store.export_glossary(conn, a.scope, include_proposed=a.all), sort_keys=False, allow_unicode=True)
            if a.out:
                Path(a.out).write_text(text, encoding="utf-8")
                print(f"wrote {a.out}")
            else:
                print(text)
        elif a.action == "review":
            items = store.to_review(conn)
            for t in items:
                ex = t["examples"][0] if t["examples"] else {}
                print(f"{t['id']}  {t['pref_label']}  [{t['type']}?, {t['scope']}, seen in {t['seen']} docs]\n"
                      f"    why: {ex.get('why', '')}\n    in \"{ex.get('title', '')}\": {ex.get('sentence', '')}")
            print(f"{len(items)} proposed: kbos vocab approve <id> [--type ...] | retire <id>" if items else "Nothing to review.")
        elif a.action in ("approve", "retire"):
            if not w:
                sys.exit(f"usage: kbos vocab {a.action} <id>")
            t = store.set_status(conn, w[0], "active" if a.action == "approve" else "retired", type=a.type)
            n = tagger.retag_term(conn, svc.settings, t["id"]) if a.action == "approve" else 0
            print(f"{t['id']}  {t['status']}: {t['pref_label']} ({t['type']})" + (f"  tagged {n} documents" if n else ""))
        elif a.action == "tag":
            ids = w or [r[0] for r in conn.execute("SELECT id FROM documents ORDER BY ingested_at DESC LIMIT ?", (a.limit,))]
            total = 0
            for doc_id in ids:
                r = tagger.tag_document(conn, svc.settings, doc_id)
                if a.infer:
                    r["inferred"] = asyncio.run(tagger.infer_document(svc, doc_id))["inferred"]
                total += r.get("terms", 0) + r.get("inferred", 0)
            print(f"tagged {len(ids)} documents: {total} term tags" + (" (with the model pass)" if a.infer else ""))
        elif a.action == "show":
            t = store.resolve(conn, " ".join(w), a.scope)
            if not t:
                sys.exit(f'no active term "{" ".join(w)}" in {a.scope}')
            print(f"{t['pref_label']} ({t['type']}, {t['scope']}): {t['definition'] or ''}\n  synonyms: {', '.join(t['alt_labels']) or '-'}")
            for lk in store.links_for(conn, term_id=t["id"]):
                where = f"doc {lk['document_id']}" if lk["document_id"] else "glossary"
                print(f"  {lk['term']} --{lk['relation']}--> {lk['target'] or '(document)'}  [{lk['provenance']}, {where}]")
        elif a.action == "graph":
            from ...vocab.graph import build
            r = build(svc, a.scope)
            print(f"{r['nodes']} nodes, {r['edges']} edges -> {r['out']}  (kbos graph ask/explain/path --graph {r['name']})")
        else:
            for t in store.listing(conn, scope=None if a.scope == "global" and a.all else a.scope,
                                   status=None if a.all else "active"):
                print(f"{t['id']}  {t['status']:<8} {t['type']:<22} {t['pref_label']}"
                      + (f"  ({', '.join(t['alt_labels'][:4])})" if t["alt_labels"] else ""))
    except VocabError as exc:
        sys.exit(str(exc))


def cmd_unknown(a):
    """Research that ends in a decision (memory/semantic/unknowns.py, M35)."""
    from ...memory.semantic import unknowns as U
    svc = _svc()
    mem, conn = svc.memory, svc.db.conn
    text = " ".join(a.words).strip()
    try:
        if a.action == "list":
            items = U.listing(conn, None if a.all else "open") + ([] if a.all else U.listing(conn, "later", limit=10))
            if not items:
                print("No open research questions. Add one: kbos unknown add \"…\" --decision \"…\" --test \"…\" --due 3d")
            for u in items:
                due = f" due {u['due_on']}" if u["due_on"] else ""
                print(f"{u['id']}  [{u['status']}{due}] {u['question']}"
                      + (f"\n    decision {u['decision_id']}" if u["decision_id"] else "")
                      + (f" · test: {u['cheapest_test']}" if u["cheapest_test"] else "")
                      + (f"\n    {u['note']}" if u["note"] else "")
                      + (f"\n    → {u['outcome']}: {u['finding'][:160]}" if u["outcome"] else ""))
        elif a.action == "add":
            u = U.add(mem, text, decision=a.decision or "", category=a.category, evidence=a.evidence or "",
                      test=a.test or "", due=a.due, scope=a.scope)
            print(f"{u['id']} [{u['status']}] {u['question']}" + (f"\n  {u['note']}" if u["note"] else "")
                  + (f"\n  affects {u['decision_id']}" if u["decision_id"] else ""))
        elif a.action == "answer":
            if not a.words:
                sys.exit('kbos unknown answer <id> --finding "…" --outcome proceed|change|stop')
            r = U.answer(mem, a.words[0], a.finding or "", a.outcome or "", revisit_when=a.revisit or "",
                         next_step=a.next or "", done_when=a.done_when or "", board=svc.board)
            print(f"{r['unknown']['id']} answered: {r['unknown']['outcome']}\n  decision {r['decision']['id']}: "
                  f"{r['decision']['conclusion'][:200]}" + (f"\n  board card {r['task']['id']}: {r['task']['title']}" if r["task"] else ""))
        elif a.action in ("park", "open"):
            if not a.words:
                sys.exit(f"kbos unknown {a.action} <id>")
            u = (U.park if a.action == "park" else U.open_up)(conn, a.words[0])
            print(f"{u['id']} is {u['status']}")
    except (U.UnknownError, ValueError, KeyError) as exc:
        sys.exit(str(exc))


def cmd_skill(a):
    """Skills learned from repeated success (memory/procedural/skills.py, M38)."""
    import asyncio
    from pathlib import Path

    from ...memory.procedural import skills as S
    svc = _svc()
    conn = svc.db.conn
    try:
        if a.action in ("list", "review"):
            items = S.to_review(conn) if a.action == "review" else S.listing(conn)
            if not items:
                print("No skills yet. They're proposed by `kbos sleep` once the same kind of work has passed 3 independent times."
                      if a.action == "list" else "Nothing to review.")
            for s in items:
                print(f"{s['id']}  [{s['status']}{', approved' if s['approved'] else ''}] v{s['version']} {s['name']}  "
                      f"· from {len(s['from_runs'])} runs · used {s['uses']}×")
        elif a.action == "propose":
            made = S.propose(svc)
            print(f"{len(made)} new proposed skill(s)" + "".join(f"\n  {s['id']}  {s['name']}" for s in made))
            if a.draft:
                for s in made:
                    asyncio.run(S.draft_steps(svc, s["id"], a.provider))
                    print(f"  drafted the steps of {s['id']} with a model (still waiting for your approval)")
        else:
            if not a.words:
                sys.exit(f"kbos skill {a.action} <skill id>")
            sid = a.words[0]
            if a.action == "show":
                s = S.get(conn, sid)
                if not s:
                    sys.exit(f"no skill {sid}")
                print(s["body"])
            elif a.action == "approve":
                print(f"{S.approve(conn, sid)['name']}: active; workers on this kind of work get it from now on")
            elif a.action == "retire":
                print(f"{S.retire(conn, sid)['name']}: retired")
            elif a.action == "edit":
                if not a.file:
                    sys.exit("kbos skill edit <id> --file sop.md")
                s = S.edit(svc, sid, Path(a.file).read_text(encoding="utf-8"))
                print(f"{s['name']}: version {s['version']} saved; approve it to use it")
    except S.SkillError as exc:
        sys.exit(str(exc))


def cmd_reflect(a):
    """Reflection (M38): proposed owner-model changes with their evidence, and how the rubrics are doing."""
    from ...memory.episodic.work import rubric_health
    from ...memory.semantic import owner_model as OM
    svc = _svc()
    conn = svc.db.conn
    try:
        if a.action == "approve" or a.action == "reject":
            for cid in a.words:
                c = OM.decide(svc, cid, a.action == "approve")
                print(f"{c['id']} {c['status']}: {c['text'][:120]}")
            return
        if a.action == "show":
            print(OM.render(conn))
            return
        r = OM.reflect(svc)
        waiting = OM.changes(conn, "proposed")
        print(f"{len(r['proposed'])} new proposal(s); {len(waiting)} waiting for you (kbos reflect approve <id> …)")
        for c in waiting:
            print(f"  {c['id']}  {c['action']} · {OM.SECTIONS[c['section']]}: {c['text'][:140]}\n      evidence: {', '.join(c['evidence'][:5])}")
        health = rubric_health(conn)
        if health:
            print("\nRubrics (last 60 days):")
            for h in health:
                print(f"  {h['rubric']:<16} applied {h['applied']:>3}  failed {h['failed']:>3}  {h['status']}"
                      + (f"\n      most common miss: {h['top_miss'][:140]}" if h["top_miss"] else ""))
        path = OM.export(svc)
        if path:
            print(f"\nYour approved owner model: {path}")
    except OM.OwnerModelError as exc:
        sys.exit(str(exc))


def cmd_work(a):
    """Finished work as searchable experience (memory/episodic/work.py, M37)."""
    from ...memory.episodic import work
    svc = _svc()
    items = work.similar(svc, " ".join(a.words), limit=a.limit) if a.words else work.listing(svc.db.conn, limit=a.limit)
    if not items:
        print("No finished work recorded yet." if not a.words else "Nothing like that in your finished work.")
    for r in items:
        verdicts = ", ".join(f"{v['rubric']} {'✓' if v['passed'] else '✗'}" for v in r["verdicts"]) or "no rubrics"
        print(f"{r['run_id']}  {r['created_at'][:10]}  [{r['outcome']}] {r['title']}  · {verdicts}"
              + (f"  · {len(r['files'])} file(s)" if r["files"] else ""))


def cmd_blueprint(a):
    """A business-blueprint run's decisions.md → draft decisions to confirm, and its open questions → unknowns (M36)."""
    from ...runtime.blueprint import BlueprintError, import_run
    svc = _svc()
    try:
        r = import_run(svc, a.run_id)
    except BlueprintError as exc:
        sys.exit(str(exc))
    print(f"{len(r['decisions'])} new draft decision(s) of {r['total_decisions']}, {len(r['unknowns'])} unknown(s)")
    for d in r["decisions"]:
        print(f"  {d['id']}  {d['title']}  (a draft: kbos decide confirm {d['id']})")
    for u in r["unknowns"]:
        print(f"  {u['id']}  [{u['status']}] {u['question']}")
    for s in r["skipped"]:
        print(f"  skipped: {s}")


def cmd_goal(a):
    from ...memory.procedural import lessons as L
    conn = _svc().db.conn
    try:
        if a.action == "add":
            x = L.add(conn, " ".join(a.words), kind="objective")
            print(f"{x['id']}  objective: {x['text']}  (the director plans with it; Today and the daily log show it)")
        elif a.action in ("done", "drop"):
            x = L.set_status(conn, a.words[0], "done" if a.action == "done" else "retired")
            print(f"{x['id']}  {x['status']}")
        else:
            for x in L.listing(conn, "objective", None if a.all else "active"):
                print(f"{x['id']}  {x['status']:<8} {x['text']}")
    except (L.LessonError, IndexError) as exc:
        sys.exit(str(exc) or "usage: kbos goal done <id>")
