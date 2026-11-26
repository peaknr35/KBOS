"""`kbos` commands: grants, privacy, launch, phone, grade, board, tasks, people, cancel, retry, evals, architecture, models, maintenance, cache, backup, store, mcp, google-auth.

Moved from cli/main.py unchanged (2026-11-11). main.py builds the parser and re-exports these."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from ...logging_setup import setup_logging
from .connect import _minutes, _set_setting  # noqa: F401


def _svc():
    """The services, looked up in main at call time (tests replace `kbos.cli.main._svc`)."""
    from .. import main
    return main._svc()


def cmd_grant(a):
    """Access that ends (M65): more access for one written job, ending by itself."""
    from ...runtime import grants as G
    conn = _svc().db.conn
    if a.scope in (None, "list"):
        items = G.listing(conn, include_ended=a.all)
        for g in items:
            state = f"{g['minutes_left']} min left" if g.get("open") else f"ended: {g['ended_reason'] or 'time limit'}"
            print(f"{g['id']}  {g['scope']} {g['level']}  ({state}){'  run ' + g['run_id'] if g['run_id'] else ''}\n    job: {g['job']}")
        print(f"{len(items)} grant(s)." if items else "No open grants. Standing access applies (kbos computer show).")
        return
    if a.scope == "end":
        if not a.level:
            sys.exit("kbos grant end <grant id>")
        print("ended" if G.end(conn, a.level) else f"no open grant {a.level}")
        return
    if not a.job:
        sys.exit('give it one written job: --job "find the subscriptions I haven\'t used in 90 days and list them"')
    try:
        g = G.grant(conn, a.scope, a.level or "commands", a.job, _minutes(a.time), run_id=a.run)
    except G.GrantError as exc:
        sys.exit(str(exc))
    print(f"granted {g['id']}: {g['scope']} {g['level']} until {g['expires_at'][:16]}" + (f", or when run {a.run} finishes" if a.run else ""))
    print(f"  job: {g['job']}")
    print("  Anything off the allow-list still asks you first. End it early: kbos grant end " + g["id"])


def cmd_privacy(a):
    """What KBOS stores and where it goes (report), and erasing everything about one person (erase), M65."""
    from pathlib import Path

    from ... import privacy_erase as E
    from ...privacy import statement
    svc = _svc()
    if a.action == "report":
        text = statement(svc)
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            print(f"written to {a.out}")
        else:
            print(text)
        return
    if not a.name:
        sys.exit('kbos privacy erase "<name>" --preview')
    try:
        pre = E.find(svc, a.name)
    except ValueError as exc:
        sys.exit(str(exc))
    for kind, items in pre["found"].items():
        print(f"{kind}: {len(items)}")
        for x in items[:8]:
            print(f"    {x['id']}  {x['label']}")
        if len(items) > 8:
            print(f"    … and {len(items) - 8} more")
    if not pre["total"]:
        print(f"nothing mentions {a.name!r}")
        return
    if not a.yes:
        print(f"\n{pre['total']} item(s) mention it. Documents are only deleted if you say which (--documents all, or ids).")
        print(f'Erase: kbos privacy erase "{a.name}" --yes --token {pre["token"]}' + (" --documents all" if pre["found"].get("documents") else ""))
        return
    try:
        r = E.erase(svc, a.name, a.token or "", "all" if a.documents == "all" else [d for d in (a.documents or "").split(",") if d])
    except ValueError as exc:
        sys.exit(str(exc))
    print("erased: " + ", ".join(f"{v} {k}" for k, v in r["removed"].items()))
    if r["documents_kept"]:
        print(f"kept {len(r['documents_kept'])} document(s) that mention it (you didn't pick them)")
    print(f"receipt (no name in it): {r['path']}\nNot reached: local backups ({len(r['not_reached']['local backups'])}), "
          "Telegram backups until they age out, and the original files in your folders.")


def cmd_launch(a):
    """The launch check (M65): what's in place before you launch something you built, with the prompt to fix the rest."""
    from ...config import load_settings
    from ...security import launch as L
    s = load_settings()
    new = dict(x.split("=", 1) for x in (a.answer or []) if "=" in x)
    answers = L.save_answers(s, a.folder, new) if new else L.load_answers(s, a.folder)
    try:
        r = L.check(a.folder, answers)
    except FileNotFoundError as exc:
        sys.exit(str(exc))
    print(L.render(r, prompts_only=a.action == "prompts"))
    if a.action == "check":
        print(f"\nReport: {L.report(_svc(), r) / 'launch.md'}")


def cmd_phone(a):
    """This phone (M63): what KBOS may take from your iPhone, and the address its Shortcuts use."""
    from ...phone import LEVELS, status
    svc = _svc()
    if a.action == "access":
        if a.level not in LEVELS:
            sys.exit(f"kbos phone access {'|'.join(LEVELS)}")
        _set_setting("phone", "access", a.level)
        print(f"phone access: {a.level} (the running KBOS picks it up on restart, or set it on the Connections screen)")
        return
    st = status(svc)
    print(f"phone access: {st['access']}  ({' | '.join(LEVELS)}: kbos phone access <level>)")
    print(f"Shortcuts send to: {st['base_url'] or '(the phone door is off: kbos remote tailscale)'}/api/phone/...")
    for kind, v in sorted(st["last"].items()):
        print(f"  last {kind}: {v['at'][:16]} ({v['items']} items)")
    print(f"  {st['documents']} documents from the phone · {st['outbox_pending']} reminders suggested, waiting on the phone")
    print("Set up the Shortcuts: docs/connect/iphone.md")


def cmd_grade(a):
    import os
    from ...runtime import rubrics
    svc = _svc()
    if a.rubric == "list":
        print("\n".join(rubrics.list_rubrics()))
        return
    if not a.target:
        sys.exit("give a file or a run id to grade")
    body = open(a.target, encoding="utf-8").read() if os.path.isfile(a.target) else rubrics.run_report(svc, a.target)
    print(asyncio.run(rubrics.grade(svc, a.rubric, body, provider=a.provider,
                                    run_id=None if os.path.isfile(a.target) else a.target)))


def _card_line(c: dict) -> str:
    who = f"  → {c['assignee']}" if c.get("assignee") else ""
    labels = f"  ({', '.join(c['labels'])})" if c["labels"] else ""
    size = f"  [{c['complexity']}/10]" if c.get("complexity") else ""
    deps = f"  waits on {', '.join(c['depends_on'])}" if c.get("depends_on") and c["status"] != "done" else ""
    return f"{c['id']}  {c['title'][:70]}{who}{labels}{size}{deps}" + (f"  run {c['run_id']}" if c.get("run_id") else "")


def cmd_board(a):
    from ...board import STATUSES
    if a.action == "next":
        c = _svc().board.next(person="you" if a.mine else None)
        if not c:
            print("Nothing to do: every open card is waiting on another card, or the board is empty.")
            return
        print(_card_line(c))
        if c["brief"]:
            print("\n" + c["brief"][:1200])
        if c["done_when"]:
            print("\nDone when: " + c["done_when"])
        return
    cards = _svc().board.list(status=a.status, person="you" if a.mine else None)
    for st in ([a.status] if a.status else STATUSES):
        group = [c for c in cards if c["status"] == st]
        if group or not a.status:
            print(f"\n{st.upper()} ({len(group)})")
            for c in group[: 50 if st != "done" else 10]:
                print("  " + _card_line(c))


def cmd_task(a):
    from ...board import AGENT_READY, BoardError
    b = _svc().board
    try:
        if a.action == "add":
            c = b.add(" ".join(a.args), brief=a.brief or "", done_when=a.done_when or "", assignee=a.to,
                      labels=[AGENT_READY] if a.agent else [], status="next" if a.next else "inbox",
                      deliverable=a.deliverable, rubrics=a.rubric or [])
        elif a.action == "context":
            ctx = b.context(a.args[0])
            print(f"Project: {ctx['project'] or '(none)'}")
            names = {"notes": "note", "wiki": "wiki", "memories": "memory", "decisions": "decision", "cards": "card", "runs": "run"}
            for key, name in names.items():
                for x in ctx[key]:
                    label = x.get("title") or x.get("content") or x.get("goal", "")
                    print(f"  {name:<9} {x.get('id', '')[:18]:<18} {str(label).splitlines()[0][:100]}")
            return
        elif a.action == "from-insight":
            c = b.from_insight(int(a.args[0]))
        elif a.action == "move":
            c = b.move(a.args[0], a.args[1])
        elif a.action == "comment":
            c = b.comment(a.args[0], " ".join(a.args[1:]))
        elif a.action == "assign":
            c = b.assign(a.args[0], a.args[1] if len(a.args) > 1 else None)
        elif a.action == "ready":
            c = b.label(a.args[0], add=[AGENT_READY])
        elif a.action == "share":
            print(b.share_text(a.args[0]))
            return
        else:  # show
            c = b.get(a.args[0])
            if not c:
                sys.exit(f"no card {a.args[0]}")
    except (BoardError, IndexError) as exc:
        sys.exit(f"task {a.action}: {exc or 'missing arguments'}")
    print(f"[{c['status']}] " + _card_line(c))
    if a.action == "show":
        if c["brief"]:
            print("\n" + c["brief"])
        if c["done_when"]:
            print(f"\nDone when: {c['done_when']}")
        for x in c["comments"]:
            print(f"\n{x['created_at'][:16]}  {x['author'] or 'kbos'} ({x['kind']}): {x['body']}")
    elif c["comments"]:
        print(f"  {c['comments'][-1]['body']}")


def cmd_people(a):
    from ...board import BoardError
    b = _svc().board
    try:
        if a.action == "add":
            p = b.add_person(a.name, kind="agent" if a.agent else "human", persona=a.agent or "", contact=a.contact or "", role=a.role)
            print(f"added {p['name']} ({p['kind']}, {p['role']})")
        elif a.action == "token":
            print(f"Board token for {a.name} (shown once; it opens the board only):\n{b.issue_token(a.name)}")
        elif a.action == "revoke":
            b.revoke(a.name)
            print(f"revoked {a.name}'s board token")
        else:
            for p in b.people():
                print(f"{p['name']:<22} {p['kind']:<6} {p['role']:<7} {p['persona'] or ''}{'  (token)' if p['has_token'] else ''}")
    except BoardError as exc:
        sys.exit(str(exc))


def cmd_cancel(a):
    from ...runtime.scheduler import cancel_run
    svc = _svc()
    if not svc.db.conn.execute("SELECT 1 FROM runs WHERE id=?", (a.run_id,)).fetchone():
        sys.exit(f"kbos: no run {a.run_id}")
    cancel_run(svc, a.run_id)
    print("canceled")


def cmd_retry(a):
    from ...runtime.scheduler import retry_task
    try:
        retry_task(_svc(), a.task_id)
    except LookupError:
        sys.exit(f"kbos: no task {a.task_id}")
    print("requeued")


def cmd_eval(a):
    from ...evals.runner import print_report, run_evals
    if a.action == "golden":
        return _golden(a)
    if a.golden:
        from ...evals import golden
        try:
            report = asyncio.run(golden.run(_svc(), provider=a.provider, only=a.only, label=a.label))
        except FileNotFoundError as exc:
            sys.exit(str(exc))
        print_report(report)
        print(f"  average score {report['summary']['avg_score']:.0%} (share of checks passed per question)")
        return
    if a.action == "gate":
        from ...evals.runner import baseline_run, gate
        svc = _svc()
        base = baseline_run(svc)
        report = asyncio.run(run_evals(svc, label="gate", provider=a.provider, only=a.only))
        print_report(report)
        problems = gate(report, base)
        if problems:
            print("\nGATE FAILED — do not ship this change:\n  " + "\n  ".join(problems))
            sys.exit(2)
        if base is None:
            svc.db.conn.execute("UPDATE eval_runs SET label='baseline' WHERE id=?", (report["id"],))
            print("\nGate passed. No baseline yet: this run is now the baseline.")
        else:
            print(f"\nGate passed (baseline {base['id']}). Prompts fingerprint {report['summary']['prompts']}.")
        return
    if a.action == "compare":
        return _eval_compare(a)
    if a.action == "prompts":
        return _eval_prompts()
    report = asyncio.run(run_evals(_svc(), label=a.label, provider=a.provider, only=a.only))
    print_report(report)
    if a.strict and report["summary"]["passed"] != report["summary"]["cases"]:
        sys.exit(2)


def _eval_prompts():
    """Per prompt group: which changed since the run before, and how its own cases did (M52)."""
    from ...evals.runner import eval_detail, group_scores, prompt_parts
    svc = _svc()
    ids = [r[0] for r in svc.db.conn.execute("SELECT id FROM eval_runs ORDER BY created_at DESC LIMIT 2")]
    if not ids:
        sys.exit("no eval runs yet: kbos eval run --provider stub")
    now_parts = prompt_parts(svc.settings)
    last = eval_detail(svc, ids[0])
    prev = eval_detail(svc, ids[1]) if len(ids) > 1 else None
    ran_parts = (last.get("summary") or {}).get("prompt_parts") or {}
    g_last, g_prev = group_scores(last["results"]), group_scores(prev["results"]) if prev else {}
    print(f"Prompt groups (newest run {ids[0]}" + (f" vs {ids[1]}" if prev else "") + "):")
    for g in ("chat", "agents", "memory", "rubrics", "profile", "other"):
        changed = ran_parts.get(g) and now_parts.get(g) and ran_parts[g] != now_parts[g]
        cur, old = g_last.get(g), g_prev.get(g)
        score = f"{cur['pass_rate']:.0%} of {cur['cases']}" if cur else "no cases"
        delta = f" (was {old['pass_rate']:.0%})" if cur and old and old["pass_rate"] != cur["pass_rate"] else ""
        flag = "  CHANGED since that run: re-run evals before shipping" if changed else ""
        if cur or changed:
            print(f"  {g:<8} {score}{delta}{flag}")


def _eval_compare(a):
    """The same offline suite on several models, one after another (M50). Paid models need --yes and stop at the cap."""
    from ...budget import status as budget_status
    from ...evals import scoreboard
    from ...evals.runner import run_evals
    svc = _svc()
    s = svc.settings
    refs = [m.strip() for m in (a.models or "").split(",") if m.strip()]
    if not refs:
        sys.exit('usage: kbos eval compare --models "ollama/qwen2.5:7b-instruct,ollama/qwen2.5:3b" [--only <area>] [--yes]')
    for ref in refs:
        prov, _, model = ref.partition("/")
        cfg = s.providers.get(prov)
        if cfg is None:
            sys.exit(f"no provider {prov!r} in settings.toml")
        if not s.provider_allowed(prov):
            sys.exit(f"{prov} isn't allowed by your privacy level ({s.privacy.level}); compare local models, or change it")
        paid = bool(cfg.prices.get(model or cfg.model)) and not cfg.local
        if paid and not a.yes:
            sys.exit(f"{ref} costs money per call: add --yes to include it (it stops at your daily cap)")
    for ref in refs:
        if (b := budget_status(svc))["over"]:
            sys.exit(f"stopped: {b['over']}")
        prov, _, model = ref.partition("/")
        print(f"\n== {ref}")
        report = asyncio.run(run_evals(svc, label="compare", provider=prov, only=a.only, model=model or None))
        sm = report["summary"]
        print(f"  {sm['passed']}/{sm['cases']} passed · ${sm['cost_usd']:.4f} · {sm.get('tokens_out', 0)} output tokens")
    print("\n" + _score_text(svc))


def _score_text(svc) -> str:
    from ...evals import scoreboard
    ev = scoreboard.from_evals(svc.db.conn, settings=svc.settings)
    lines = ["Model value (newest offline-suite run per model):"]
    for r in ev:
        ppd = ("price not set" if r["unpriced"] else "local, free" if r["free"]
               else f"{r['pass_per_dollar']:,.0f} per $" if r["pass_per_dollar"] else "—")
        tok = f"{r['output_tokens_per_task']:>5}" if r["output_tokens_per_task"] else "    —"
        lines.append(f"  {r['model']:<40} {r['pass_rate']:>4.0%} passed · {ppd:>14} · ${r['cost_per_task']:.4f}/task · "
                     f"{tok} out tok/task · {r['latency_ms']} ms")
    if not ev:
        lines.append('  no runs yet: kbos eval compare --models "provider/model,provider/model"')
    if rec := scoreboard.recommend(ev):
        lines.append(f"\nBest value: {rec['model']} ({rec['why']}). Apply per role: kbos models use <role> {rec['model']}")
    use = scoreboard.from_usage(svc.db.conn)
    if use:
        lines.append("\n" + "Real use, last 30 days:")
        for u in use:
            thumbs = f" · {u['thumbs_up']:.0%} 👍" if u["thumbs_up"] is not None else ""
            lines.append(f"  {u['role']:<11} {u['model']:<40} {u['calls']:>5} calls · {u['output_tokens_per_call']:>5} out tok/call · "
                         f"${u['cost_usd']:.4f}{thumbs}")
    return "\n".join(lines)


def cmd_architecture(a):
    from .. import architecture as A
    if a.check:
        missing = A.unexplained()
        for p in missing:
            print(f"  no recorded reason: {p}/  (write an ADR in docs/decisions/, or a `Why:` line in its CONTEXT.md)")
        print(f"{len(A.parts()) - len(missing)} of {len(A.parts())} parts have a recorded reason.")
        sys.exit(1 if missing and a.strict else 0)
    out = A.write()
    print(f"Wrote {out.relative_to(A.ROOT)}: {len(A.parts())} parts, {len(A.unexplained())} without a recorded reason.")


def cmd_models(a):
    from ...evals import scoreboard
    from ...paths import settings_file
    svc = _svc()
    if a.action == "use":
        if not (a.role and a.ref):
            sys.exit("usage: kbos models use <role> <provider/model>   (roles: " + ", ".join(scoreboard.SETTABLE) + ")")
        try:
            print("Set " + scoreboard.use_model(settings_file(), a.role, a.ref) + ". Restart KBOS to use it (kbos up --restart).")
        except ValueError as e:
            sys.exit(str(e))
        return
    print(_score_text(svc))


def _golden(a):
    from ...evals import golden
    svc = _svc()
    s = svc.settings
    if a.sub == "add":
        if not a.question:
            sys.exit('kbos eval golden add --question "…" [--doc "title part"] [--fact "…"] [--abstain]')
        c = golden.add(s, a.question, docs=a.doc or [], facts=a.fact or [], abstain=a.abstain)
        print(f"added {c['id']} to {golden.path(s)}")
    elif a.sub == "draft":
        cases = golden.load(s)
        if cases and not a.yes:
            sys.exit(f"{golden.path(s)} already has {len(cases)} questions; --yes adds drafts after them")
        drafts = golden.draft(svc, n=a.n)
        for d in drafts:
            golden.add(s, d["question"], docs=d["docs"])
        print(f"drafted {len(drafts)} starter questions into {golden.path(s)}\n"
              "Open it and rewrite each as a question you'd really ask, add `facts` the right answer must contain,\n"
              "and add a few `abstain: true` questions your notes can't answer. Then: kbos eval run --golden")
    else:  # list
        cases = golden.load(s)
        if not cases:
            print(f"No golden questions yet ({golden.path(s)}). kbos eval golden draft  or  kbos eval golden add --question …")
        for c in cases:
            print(f"{c['id']:<5} {c['question'][:80]}" + (f"  · docs: {', '.join(c.get('docs') or [])[:40]}" if c.get("docs") else "")
                  + (f"  · {len(c.get('facts') or [])} facts" if c.get("facts") else "") + ("  · should abstain" if c.get("abstain") else ""))


def cmd_maintenance(a):
    from ...runtime.maintenance import run_maintenance
    print(json.dumps(run_maintenance(_svc()), indent=2))


def cmd_cache(a):
    from ...knowledge import cache
    svc = _svc()
    if a.action == "clear":
        print(f"cleared {cache.clear(svc.db.conn)} cached answers")
        return
    st = cache.stats(svc.db.conn, hours=a.hours)
    print(f"last {a.hours}h: {st['questions']} questions, {st['cache_hits']} from the cache ({st['cache_hit_rate']:.0%}), "
          f"{st['cheap_share']:.0%} of model answers on the cheap model")


def cmd_backup(a):
    """`kbos backup restore-test`: copy the live database, open the copy, check it, time it (storage/restore_test.py)."""
    from ...config import get_settings
    from ...storage import restore_test
    s = get_settings()
    r = restore_test.run(s.db_path, s.data_dir, keep=a.keep)
    age = r.get("newest_backup_hours")
    print(f"restore test {'passed' if r['ok'] else 'FAILED'}: {r.get('size_mb', 0):,} MB, {r.get('tables', 0)} tables, "
          f"copy {r.get('copy_seconds', 0)} s, copy + check {r['seconds']} s")
    for t, (live, copy) in (r.get("counts") or {}).items():
        print(f"  {t:12} live {live:,} · copy {copy:,}")
    print(f"  newest kept copy in data/backups: {'none' if age is None else f'{age} h old'}"
          + (f" · kept {r['kept']}" if r.get("kept") else ""))
    for name in r.get("broken_copies") or []:
        print(f"  not a backup (the copy never finished; safe to delete once you've checked): data/backups/{name}")
    for p in r["problems"]:
        print(f"  problem: {p}")
    if not r["ok"]:
        sys.exit(1)


def cmd_store(a):
    from ... import storage_remote as sr
    if a.action == "init":
        gone = sr.missing()
        if sr.crypto.KEY_ENV not in gone:
            print("KBOS_STORAGE_KEY is already set in .env — keeping it (it is never shown). Back it up somewhere safe.")
        elif getattr(a, "write", False):    # straight into .env: the key never appears on screen or in a transcript
            import os
            from ... import paths
            from ..install import _set_env
            key = sr.generate_key()
            _set_env(paths.ENV_FILE, sr.crypto.KEY_ENV, key)
            os.environ[sr.crypto.KEY_ENV] = key
            print(f"KBOS_STORAGE_KEY written to {paths.ENV_FILE.name} (not shown). Back up .env somewhere safe: without this "
                  "key the stored files can't be decrypted.")
        else:
            print("Or run `kbos store init --write` to put the key into .env without showing it.")
            print("Add this line to .env (and back it up — without it the stored files can't be decrypted):\n")
            print(f"{sr.crypto.KEY_ENV}={sr.generate_key()}\n")
        rest = [n for n in gone if n != sr.crypto.KEY_ENV]
        if rest:
            print("Still missing in .env: " + ", ".join(rest) + "  (setup: docs/operations/telegram-storage.md)")
        return
    svc = _svc()
    st = sr.store_for(svc)
    if a.action == "status":
        print(json.dumps({**st.status(), "recent": st.list(limit=10)}, indent=2, default=str))
        return
    if not st.enabled:
        sys.exit("Telegram storage is off — set " + ", ".join(sr.missing()) + " in .env (run `kbos store init`)")
    if a.action == "upload":
        if not a.target:
            sys.exit("usage: kbos store upload <path>")
        from ...jobs import Job
        from pathlib import Path
        p = Path(a.target)
        with Job(svc, f"Upload {p.name} to Telegram", total=1, unit="chunks", kind="storage") as job:
            rec = st.upload_file(p, on_chunk=lambda i, t: job.progress(i, total=t, force=True))
        print(f"stored {rec['name']} as {rec['id']} ({rec['size']:,} bytes, {len(rec['chunks'])} chunk(s))")
    elif a.action == "restore":
        if not a.target:
            sys.exit("usage: kbos store restore <id> [--out PATH]")
        from pathlib import Path
        print(f"restored to {sr.restore_file(svc, a.target, Path(a.out) if a.out else None)}")
    elif a.action == "backup":
        rec = sr.backup_db(svc)
        print(f"database snapshot stored as {rec['id']} ({rec['size']:,} bytes)")
    elif a.action == "recover":
        from pathlib import Path
        out = Path(a.out or svc.settings.data_dir / "restored" / "kbos-recovered.sqlite")
        r = st.recover_db(out)
        print(f"recovered snapshot {r['name']} to {out}")
        print("Stop KBOS, then replace data/kbos.sqlite with it to get everything back.")
    elif a.action == "sync":
        print(json.dumps(sr.sync_pass(svc, backup=False), indent=2))
    elif a.action == "cleanup":
        from ...storage_remote import archive
        found = archive.leftover_snapshots(svc)
        gb = sum(p.stat().st_size for p in found) / 1e9
        for p in found:
            print(f"  {p}  {p.stat().st_size / 1e9:.1f} GB")
        if not found:
            print("No leftover backup copies.")
        elif not a.yes:
            print(f"{len(found)} leftover copies, {gb:.1f} GB. They're copies of your database from backups that were cut off; "
                  "your real database (data/kbos.sqlite) isn't touched. Delete them: kbos store cleanup --yes")
        else:
            try:
                n, size = archive.remove_leftovers(svc)
            except RuntimeError as e:
                sys.exit(str(e))
            print(f"Removed {n} leftover copies ({size / 1e9:.1f} GB).")


def cmd_mcp(a):
    from ...mcp import serve_stdio
    serve_stdio(_svc())


def cmd_google_auth(a):
    from ...integrations.google import interactive_auth
    interactive_auth(_svc().settings)
