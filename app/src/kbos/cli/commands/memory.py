"""`kbos` commands: context, observer, standing answers, receipts, capsules, decisions, release, memory import, handoff, plugins, embed, sleep, trust, remember, recall, troubleshoot, timer, approved answers, memory review, forget, correct, today.

Moved from cli/main.py unchanged (2026-11-11). main.py builds the parser and re-exports these."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from ...logging_setup import setup_logging


def _svc():
    """The services, looked up in main at call time (tests replace `kbos.cli.main._svc`)."""
    from .. import main
    return main._svc()


def cmd_context(a):
    from ...session_brief import main as brief          # light on purpose: it runs on every AI session start
    brief((["--for-hook"] if a.for_hook else []) + (["--cwd", a.cwd] if a.cwd else []) + ["--max-tokens", str(a.max_tokens)])


def cmd_observer(a):
    """The session observer (M67): status · label <id> yes|no · speak · quiet. It starts log-only."""
    from ...config import load_settings
    from ... import observer as O
    s = load_settings()
    folder = s.observer_dir
    if a.action == "status":
        st = O.status(folder)
        print(f"observer: {'on' if s.observer.on else 'off ([observer] on = true)'} · "
              f"{'KILLED (remove ' + str(folder / O.KILL) + ')' if st['killed'] else 'speaking' if st['speaking'] else 'log-only'}")
        print(f"  last canary: {str(st['canary_age_s']) + ' s ago' if st['canary_age_s'] is not None else 'never (is kbos up running?)'}")
        print(f"  prepared {st['prepared']} · would have said {st['would_fire']} · shown {st['shown']}")
        rate = f"{st['useful_rate']:.0%}" if st["useful_rate"] is not None else "-"
        print(f"  labelled {st['labelled']} ({st['useful']} useful, {rate}); speaking needs {O.MIN_LABELS} labels at "
              f"{O.MIN_USEFUL:.0%}")
    elif a.action == "label":
        if len(a.words) >= 2:
            O.label(folder, a.words[0], a.words[1].lower() in ("y", "yes", "useful", "1", "true"))
            print(f"labelled {a.words[0]}")
            return
        todo = O.status(folder)["unlabelled"]
        if not todo:
            print("nothing to label yet")
        for e in todo[-10:]:
            print(f"{e.get('id')}  [{e.get('trigger')}] after: {str(e.get('prompt', ''))[:80]}")
            for o in e.get("offers", []):
                print(f"    {o.get('type'):<12} id:{o.get('id')}  why: {o.get('reason')}")
        if todo:
            print("label one: kbos observer label <id> yes|no")
    elif a.action == "speak":
        ok, why = O.speak(folder)
        print(why)
        if not ok:
            raise SystemExit(1)
    elif a.action == "quiet":
        (folder / O.SPEAK).unlink(missing_ok=True)
        print("log-only again: offers are recorded, never printed")


def cmd_standing(a):
    from ...memory.semantic import standing
    svc = _svc()
    conn = svc.db.conn
    try:
        if a.action == "add":
            if not a.args:
                sys.exit('usage: kbos standing add "<question>" --scope project:<name>')
            q = standing.add(conn, a.scope or "global", " ".join(a.args))
            print(f"added {q['id']} [{q['scope']}] {q['question']}. Sleep proposes its answer; or: kbos standing refresh {q['id']}")
            return
        if a.action in ("show", "refresh", "approve"):
            if not a.args:
                sys.exit(f"usage: kbos standing {a.action} <id>")
            q = {"show": lambda: standing.get(conn, a.args[0]), "refresh": lambda: standing.propose_refresh(svc, a.args[0]),
                 "approve": lambda: standing.approve(conn, a.args[0])}[a.action]()
            print(f"{q['id']} [{q['scope']}] {q['status']} · {q['question']}")
            print("Approved answer:\n" + (q["answer"] or "(none yet)"))
            if q["status"] == "proposed":
                print(f"\nProposed (approve with: kbos standing approve {q['id']}):\n" + (q["proposed_answer"] or "(nothing found)"))
            return
    except KeyError:
        sys.exit("no such standing question")
    except ValueError as e:
        sys.exit(str(e))
    for q in standing.list_questions(conn, a.scope):
        print(f"{q['id']}  {q['status']:9} [{q['scope']}] {q['question'][:90]}")


def cmd_receipts(a):
    """Receipt IDs of recent Claude Code answers (M68): pointers only. Old ones are pruned here, never in the hook."""
    from pathlib import Path
    from ...config import load_settings
    from ...capsules import receipt
    out = load_settings().data_dir / "receipts"
    gone = receipt.prune(out=out)
    got = receipt.last(1 if a.last else a.limit, out)
    for r in got:
        print(f"{r['id']}  {r['at'][:16]}  {Path(r.get('cwd') or '.').name:<24} {r.get('model') or ''}")
    if not got:
        print("No receipts yet. They come from Claude Code's Stop hook: kbos connect claude-code --hook")
    elif not a.last:
        print('Keep one: kbos capsule save --from <rcpt_id> [--title "…"]' + (f"  ({gone} older than 30 days pruned)" if gone else ""))


def cmd_capsule(a):
    """Context capsules (M68): save · show [--paste|--ctp] · history · list · revoke [--purge] · share · promote."""
    from pathlib import Path
    from ... import capsules as C
    svc = _svc()
    conn = svc.db.conn
    try:
        if a.action == "save":
            if a.from_receipt:
                from ...capsules import receipt
                from ...session_brief import project_scope
                r = receipt.find(a.from_receipt, svc.settings.data_dir / "receipts")
                if not r:
                    sys.exit(f"no receipt {a.from_receipt} (kbos receipts lists them; they last 30 days)")
                turn = receipt.read_turn(r)
                if "error" in turn:
                    sys.exit(turn["error"])
                items = C.from_turn(turn["prompt"], turn["answer"]) + [{"text": t, "label": lab} for lab, t in a.item or []]
                scope = a.scope or (project_scope(conn, Path(r["cwd"])) if r.get("cwd") else "global")
                title = a.title or " ".join(turn["prompt"].split())[:80]
                c = C.save(conn, title, items, scope=scope, parent=a.parent, receipt=r["id"], tool="receipt", model=turn["model"])
            else:
                if not a.item or not a.title:
                    sys.exit('usage: kbos capsule save --from rcpt_… | --title "…" --item constraint "…" [--item you_said "…"]')
                c = C.save(conn, a.title, [{"text": t, "label": lab} for lab, t in a.item], scope=a.scope or "global",
                           parent=a.parent, tool="cli")
            print(f"saved {c['id']} [{c['scope']}] {c['title']} ({len(c['items'])} items)")
            print(f"load it in any connected AI: load_context(\"{c['id']}\") · paste it: kbos capsule show {c['id']} --paste")
            return
        if a.action == "list":
            for c in C.listing(conn, a.scope, include_revoked=a.all):
                print(f"{c['id']}  {c['status']:7} [{c['scope']}] {c['title'][:70]}  ({c['model'] or c['source_tool']}, {c['created_at'][:16]})")
            return
        if not a.args:
            sys.exit(f"usage: kbos capsule {a.action} <ctx_id>")
        cid = a.args[0]
        c = C.get(conn, cid)
        if not c:
            sys.exit(f"no capsule {cid}")
        if a.action == "show":
            hist = C.history(conn, cid)
            if a.ctp:
                print(json.dumps(C.to_ctp(c), indent=2, ensure_ascii=False))
            elif a.paste:
                print(C.to_paste(c, hist))
            else:
                print(C.render(c, hist))
        elif a.action == "history":
            for h in C.history(conn, cid):
                print(f"{h['id']}  {h['status']:7} {h['title'][:60]}  {h['model'] or h['source_tool']}  {h['created_at'][:16]}")
        elif a.action == "revoke":
            C.revoke(conn, cid, purge=a.purge)
            if a.purge and c.get("receipt_id"):
                from ...capsules import receipt
                receipt.forget(c["receipt_id"], svc.settings.data_dir / "receipts")
            print(f"{'purged' if a.purge else 'revoked'} {cid}; its share links ended")
        elif a.action == "share":
            token, g = C.share(conn, cid, a.days)
            print(f"read-only link (shown once), open until {g['expires_at'][:16]}: "
                  f"http://127.0.0.1:{svc.settings.server.port}/api/capsules/shared/{token}")
            print(f"end it early: kbos grant end {g['id']}  (or revoke the capsule)")
        elif a.action == "promote":
            if len(a.args) < 2 or not a.args[1].isdigit():
                sys.exit(f"usage: kbos capsule promote {cid} <item number>  (numbers from: kbos capsule show {cid})")
            d = C.promote(svc, cid, int(a.args[1]))
            print(f"{d.action}: {d.memory_id or '-'} {d.reason}")
    except C.CapsuleError as e:
        sys.exit(str(e))


def cmd_decide(a):
    from ...memory.semantic.decisions import render
    dec = _svc().decisions
    if a.action == "add":
        if not a.args:
            sys.exit('usage: kbos decide add "<title>" --conclusion … [--assume …] [--flips-if …] [--review 30d]')
        try:
            d = dec.record(" ".join(a.args), a.conclusion or "", question=a.question or "", options=a.option or [],
                           assumptions=a.assume or [], flips_if=a.flips_if or [], review=a.review)
        except ValueError as exc:
            sys.exit(f"kbos: {exc}")
    elif a.action in ("show", "confirm", "outcome"):
        if not a.args or (a.action == "outcome" and len(a.args) < 2):
            sys.exit(f"usage: kbos decide {a.action} <decision-id>" + (' "how it turned out"' if a.action == "outcome" else ""))
        if dec.get(a.args[0]) is None:
            sys.exit(f"kbos: no decision {a.args[0]}")
        d = {"show": lambda: dec.get(a.args[0]), "confirm": lambda: dec.confirm(a.args[0]),
             "outcome": lambda: dec.outcome(a.args[0], " ".join(a.args[1:]))}[a.action]()
    else:
        items = dec.due() if a.due else dec.list(status=a.status)
        print("\n\n".join(render(d) for d in items) or ("No decisions due for review." if a.due else "No decisions recorded yet."))
        return
    print(render(d))


def cmd_release(a):
    from ...memory.semantic import claims
    conn = _svc().db.conn
    if a.action == "publish":
        r = claims.publish(conn, note="published by you")
        print(f"v{r['version']}{' (unchanged)' if r['unchanged'] else ''}: {len(r['manifest'])} approved claims")
    elif a.action == "rollback":
        print(f"active: v{claims.rollback(conn)['version']}")
    elif a.action == "activate":
        try:
            print(f"active: v{claims.activate(conn, int(a.version))['version']}")
        except (KeyError, TypeError, ValueError):
            sys.exit(f"kbos: no release {a.version} (kbos release lists them)")
    else:
        for r in claims.list_releases(conn):
            print(f"{'*' if r['active'] else ' '} v{r['version']:<4} {r['claims']:>4} claims  {r['created_at'][:16]}  {r['note']}")


def cmd_import_memory(a):
    """Seed KBOS's memory from a Claude memory export or a Perplexity data export (see memory/importers.py)."""
    from pathlib import Path
    from ...jobs import Job
    from ...memory.semantic.importers import run_import
    svc = _svc()
    if a.dry_run:
        print(json.dumps(run_import(svc, Path(a.path), dry_run=True), indent=2))
        return
    with Job(svc, f"Import memories ({Path(a.path).name})", unit="items", kind="ingest") as job:
        r = run_import(svc, Path(a.path), progress=lambda i, n, cur: job.progress(i, current=cur, total=n))
        job.log(f"{r['memories_found']} memories found · {r.get('memories')} · {r['threads_found']} threads · "
                f"{r.get('learned_from_questions', 0)} learned from your questions")
    print(json.dumps(r, indent=2))


def cmd_handoff(a):
    d = _svc().memory.remember(a.note, kind="handoff", source=("handoff", "cli"))
    print(f"{d.action}: tomorrow's brief starts with this" if d.action == "accept" else f"{d.action}: {d.reason}")


def cmd_plugins(a):
    from ...tools.plugins import listing
    for p in listing():
        state = "on " if p["enabled"] else "off"
        why = f" — missing {', '.join(p['missing_env'])} in .env" if p.get("missing_env") else (f" — error: {p['error']}" if p.get("error") else "")
        print(f"[{state}] {p['name']}: {p.get('description', '')}{why}")
        for t in p["tools"]:
            print(f"        {t['name']}{'  (needs approval)' if t['side_effect'] else ''}")


def cmd_embed(a):
    from ...providers.embeddings import embed_pending, estimate
    svc = _svc()
    est = estimate(svc, include_code=a.include_code)
    if not est["available"]:
        sys.exit("Semantic memory is off: set [models] embedding = \"ollama/nomic-embed-text\" (or openai/text-embedding-3-small) "
                 "in factory/config/settings.toml, and make sure that provider works.")
    print(f"{est['model']}: {est['chunks']:,} passages + {est['memories']:,} memories to embed, ≈{est['tokens']:,} tokens, "
          f"≈${est['cost_usd']:.2f}")
    g = est["guard"]
    if g["too_big"] and not a.limit:
        sys.exit(f"Too big for this machine: {g['vectors']:,} vectors ≈ {g['matrix_gb']} GB in memory, more than a quarter of "
                 f"{g['ram_gb']} GB RAM. Semantic search keeps every vector in one matrix; at this size it needs an ANN index "
                 "(see docs/operations/production-readiness.md). Embed part of the library with --limit, or --include-code off.")
    if a.dry_run:
        return
    print(json.dumps(embed_pending(svc, include_code=a.include_code, limit=a.limit), indent=2))


def cmd_sleep(a):
    from ...memory.loop.consolidate import consolidate
    print(json.dumps(asyncio.run(consolidate(_svc(), use_llm=not a.no_llm)), indent=2))


def cmd_trust(a):
    _svc().memory.set_trust(a.memory_id, a.level)
    print(f"{a.memory_id}: trust {a.level}")


def cmd_remember(a):
    m = _svc().memory
    d = m.remember(a.text, kind=a.kind, pinned=a.pin, scope=a.scope)
    if d.memory_id and (a.valid_from or a.until):
        try:
            m.set_validity(d.memory_id, a.valid_from, a.until)
        except ValueError as exc:
            sys.exit(str(exc))
    window = f" (applies {a.valid_from or 'now'} to {a.until or 'open-ended'})" if (a.valid_from or a.until) else ""
    print(f"{d.action}: {d.memory_id or ''} {d.reason}{window}")


def cmd_recall(a):
    m = _svc().memory
    if a.as_of and a.query:                   # what was true on that date (M56)
        try:
            p = m.recall(" ".join(a.query), scope=a.scope, as_of=a.as_of, as_known=a.as_known)
        except ValueError as exc:
            sys.exit(str(exc))
        print(p.text or f"(nothing was recorded as true on {a.as_of})")
        return
    items = m.recent(days=a.days) if a.recent or not a.query else m.search(" ".join(a.query), limit=a.limit, scope=a.scope)
    for it in items:
        flag = "*" if it["pinned"] else " "
        print(f"{flag} {it['id']}  [{it['kind']}] {it['content']}  ({it['created_at'][:10]}, {it['status']})")
    if not items:
        print("(nothing found)")


def cmd_troubleshoot(a):
    """Guided troubleshooting (M58): checks rule causes in and out; a cause is named only when one is left."""
    from ... import troubleshoot as T
    svc = _svc()
    if a.list or not a.playbook:
        pbs = T.available(svc.settings)
        for pb in pbs.values():
            print(f"{pb.id}  {pb.title}  ({len(pb.questions)} checks, {len(pb.causes)} causes){'  PROBLEMS' if pb.problems else ''}")
        print(f"{len(pbs)} playbook(s). Yours go in {svc.settings.playbooks_dir} (copy factory/templates/troubleshooting/_template.yaml)")
        return
    try:
        pb = T.find(svc.settings, a.playbook)
    except T.PlaybookError as exc:
        sys.exit(str(exc))
    if a.check:
        print("\n".join(f"  - {p}" for p in pb.problems) if pb.problems else f"{pb.id}: every reference resolves")
        sys.exit(1 if pb.problems else 0)
    if pb.problems:
        sys.exit(f"{pb.id} has problems (kbos troubleshoot --check {pb.id})")
    readings = {}
    for pair in a.answer or []:
        qid, _, key = pair.partition("=")
        if qid not in pb.questions or key not in (pb.questions[qid].get("answers") or {}):
            sys.exit(f"--answer {pair}: unknown check or answer (checks: {', '.join(pb.questions)})")
        readings[qid] = key
    while True:
        v = T.verdict(pb, readings)
        if v["status"] != "need_check" or not v["next"] or a.answer or not sys.stdin.isatty():
            break
        q = pb.questions[v["next"]]
        keys = list((q.get("answers") or {}))
        print(f"\n{q['text']}")
        for n, k in enumerate(keys, 1):
            print(f"  {n}. {q['answers'][k].get('label', k)}")
        got = input("answer (number, or enter to stop): ").strip()
        if not got:
            break
        if not got.isdigit() or not 1 <= int(got) <= len(keys):
            print("pick one of the numbers")
            continue
        readings[v["next"]] = keys[int(got) - 1]
    print("\n" + T.render(pb, v))
    if v["status"] == "cause" and a.approve:
        from ...knowledge import approved
        conn = svc.db.conn
        checks = "; ".join(f"{pb.questions[q]['text']} {pb.questions[q]['answers'][k].get('label', k)}" for q, k in readings.items())
        fixes = "\n".join(f"- {f.get('action')} (check: {f.get('check', '')})" for f in v["fixes"])
        item = approved.approve(conn, approved.propose(
            conn, f"{pb.title}: {checks}", f"Cause: {pb.causes[v['cause']]['label']}.\nFixes to try:\n{fixes}")["id"])
        print(f"saved as approved answer {item['id']}")


def cmd_timer(a):
    """Time saved, measured (M57): the usual way vs with KBOS."""
    from ...proof import timing
    svc = _svc()
    conn = svc.db.conn
    mode = "baseline" if a.baseline else "assisted"
    try:
        if a.action == "start":
            t = timing.start(conn, a.target or "untitled", mode)
            print(f"timing {t['id']} ({mode}): kbos timer stop {t['id']} when the answer is agreed")
        elif a.action == "stop":
            t = timing.stop(conn, a.target, True if a.came_back else (False if a.held else None))
            print(f"{t['id']}: {t['minutes']} min" + (f", ${t['cost_usd']}" if t.get("cost_usd") is not None else ""))
        elif a.action == "add":
            if not a.minutes:
                sys.exit('kbos timer add "<question>" --minutes N [--baseline]')
            t = timing.add(conn, a.target or "untitled", a.minutes, mode, True if a.came_back else (False if a.held else None))
            print(f"recorded {t['id']}: {t['minutes']} min ({mode})")
        elif a.action == "came-back":
            t = timing.mark_recurred(conn, a.target, True)
            if t is None:
                sys.exit(f"kbos: no timing {a.target}")
            print(f"{t['id']}: marked as came back")
        else:
            r = timing.report(conn)
            print(timing.summary_line(r))
            if a.save:
                from ... import onboard as O
                rec = O.load_record(svc.settings.setup_dir / "answers.yaml")
                eid = timing.save(conn, svc.settings.next_yes_dir, rec.get("answers") or {})
                print(f"saved as {eid} in {svc.settings.next_yes_dir}: kbos pitch can use it")
    except (KeyError, ValueError) as exc:
        sys.exit(str(exc))


def cmd_answers(a):
    """Approved answers (M57): the answers you signed off as official."""
    from ...knowledge import approved
    conn = _svc().db.conn
    if a.action == "list":
        items = approved.listing(conn, a.status)
        for it in items:
            flag = f"  (re-check: {len(it['stale'])} source(s) changed)" if it.get("stale") else ""
            print(f"{it['id']}  [{it['status']}{flag}] {it['question']}\n    {it['answer'][:200]}")
        print(f"{len(items)} answer(s)" if items else "(no approved answers yet: kbos answers add \"<question>\" \"<answer>\")")
    elif a.action == "add":
        if not (a.a and a.b):
            sys.exit('kbos answers add "<question>" "<answer>"')
        it = approved.approve(conn, approved.propose(conn, a.a, a.b)["id"])
        print(f"approved {it['id']}: asked again, KBOS gives this answer")
    elif a.action == "from":
        if not a.a:
            sys.exit("kbos answers from <answer-id>  (the id of a chat answer)")
        try:
            it = approved.approve(conn, approved.from_answer(conn, a.a)["id"])
        except KeyError as exc:
            sys.exit(str(exc))
        print(f"approved {it['id']} with {len(it['citations'])} source(s): {it['question']}")
    else:
        if not a.a or approved.get(conn, a.a) is None:
            sys.exit(f"kbos answers {a.action} <id>  (see: kbos answers list)")
        if a.action == "approve":
            approved.approve(conn, a.a)
            print(f"approved {a.a}")
        else:
            approved.retire(conn, a.a)
            print(f"retired {a.a}")


def cmd_memory(a):
    """The review queue (M56): what waits for you, and your decision on it."""
    m = _svc().memory
    if a.action == "health":                  # trust health (M60): read-only counts of what weakens trust
        from ...memory.metamemory.health import render, report
        print(render(report(m.db.conn, m.settings.memory.confirm_after_days)))
        return
    if a.action == "export":                  # memory you own (M60): JSON or Markdown, with sources and history
        from ...memory.export import write
        out = write(m.db.conn, a.out or ("kbos-memory.json" if a.format == "json" else "kbos-memory"), a.format)
        print(f"exported {out['memories']} memories ({out['sources']} sources, {out['events']} history lines) to {out['path']}")
        print("bring it back anywhere with: kbos import-memory " + out["path"])
        return
    if a.action == "confirm" and not a.id:    # still true? (M60): the facts nobody confirmed in a long time
        from ...memory.metamemory.confirm import due
        days = m.settings.memory.confirm_after_days
        items = due(m.db.conn, days)
        for x in items:
            print(f"{x['id']}  [{x['kind']}] {x['content']}  (last confirmed {x['last_confirmed'][:10]})")
        print(f"{len(items)} not confirmed in {days} days. Still true: kbos memory confirm <id> · changed: kbos correct <id> \"…\""
              if items else ("(nothing to re-confirm)" if days else "re-confirming is off ([memory] confirm_after_days = 0)"))
        return
    if a.action == "ladder":                  # the trust ladder (M57): where you are, and what your record earns
        from ...memory.metamemory import ladder
        rec = ladder.record(m.db.conn)
        print(ladder.suggestion(ladder.level(m.settings.memory), rec))
        return
    if a.action == "review":
        queue = m.review_queue()
        for q in queue:
            print(f"{q['id']}  [{q['status']}, {q['kind']}] {q['content']}")
            if q.get("rival"):
                print(f"    contradicts {q['rival']['id']}: {q['rival']['content']}")
            if q.get("source"):
                print(f"    from {q['source'].get('label') or q['source']['source_type']}: {q['source']['excerpt'][:100]}")
        from ...world import World
        people = World(m.db.conn).proposals()          # M73: people and actions from other sources wait here too
        for p in people:
            print(f"{p['id']}  [person proposal, {p['kind']} from {p['source']}] {p['payload']}"
                  + (f"  ({p['why']})" if p["why"] else ""))
        waiting = len(queue) + len(people)
        print(f"{waiting} waiting. kbos memory approve <id> · edit <id> \"your wording\" · reject <id> · resolve <keep-id> <drop-id>"
              if waiting
              else "(nothing waiting)")
        return
    if a.id and a.id.startswith("wprop_") and a.action in ("approve", "reject"):
        from ...world import NotFound, World
        w = World(m.db.conn)
        try:
            print(f"accepted: {w.accept(a.id)}" if a.action == "approve" else (w.reject(a.id) or f"rejected {a.id}: nothing was written"))
        except (NotFound, ValueError) as exc:
            sys.exit(str(exc))
        return
    if not a.id:
        sys.exit(f"kbos memory {a.action} needs a memory id (see: kbos memory review)")
    if a.action == "why":
        w = m.why(a.id)
        if w is None:
            sys.exit(f"no memory {a.id}")
        mem = w["memory"]
        print(f"{mem['id']}  [{mem['kind']}, {mem['status']}, trust {mem.get('trust') or '?'}] {mem['content']}")
        span = f"{(mem.get('valid_from') or mem['created_at'])[:10]} → {(mem.get('valid_until') or 'now')[:10]}"
        print(f"  true: {span}   recorded {mem['created_at'][:10]}" + (f", stopped holding it {mem['expired_at'][:10]}" if mem.get("expired_at") else ""))
        for src in mem.get("sources", []):
            if src["source_type"] not in ("memory", "conflicts_with"):
                link = src.get("link") or {}
                where = f"  [open: conversation {link['conversation_id']}]" if link.get("kind") == "conversation" else ""
                print(f"  from {src.get('label') or src['source_type']} ({src['created_at'][:10]}): {src['excerpt'][:100]}{where}")
        for e in w["events"]:
            other = f" ↔ {e['related_id']}" if e.get("related_id") else ""
            whose = "" if e["memory_id"] == mem["id"] else f" (on {e['memory_id']})"
            print(f"  {e['at'][:16]}  {e['event']} by {e['actor']}{other}{whose}{' — ' + e['note'] if e.get('note') else ''}")
        for old in w["replaced"]:
            print(f"  replaced: {old['id']} {old['content']}")
        if w["replaced_by"]:
            print(f"  replaced by: {w['replaced_by']['id']} {w['replaced_by']['content']}")
        return
    if a.action == "approve":
        if m.get(a.id) is None:
            sys.exit(f"kbos: no memory {a.id}")
        m.approve(a.id)
        print(f"kept {a.id}")
    elif a.action == "reject":
        try:
            m.reject(a.id)
        except (KeyError, ValueError) as exc:
            sys.exit(str(exc))
        print(f"rejected {a.id}: never used (hidden, not deleted)")
    elif a.action == "edit":
        if not a.other:
            sys.exit('kbos memory edit <id> "your wording"')
        try:
            d = m.edit_and_approve(a.id, a.other)
        except (KeyError, ValueError) as exc:
            sys.exit(str(exc))
        print(f"kept your version as {d.memory_id}: {d.content}")
    elif a.action == "confirm":
        try:
            m.confirm(a.id)
        except KeyError:
            sys.exit(f"no memory in use with id {a.id}")
        print(f"{a.id}: confirmed as still true")
    elif a.action == "resolve":
        if not a.other:
            sys.exit("kbos memory resolve <keep-id> <drop-id>")
        missing = [x for x in (a.id, a.other) if m.get(x) is None]
        if missing:
            sys.exit(f"kbos: no memory {', '.join(missing)}")
        try:
            m.resolve_conflict(a.id, a.other)
        except (KeyError, ValueError) as exc:    # a missing id, or not a pair that can be resolved
            sys.exit(f"kbos: {exc.args[0] if exc.args else exc}")
        print(f"kept {a.id}; {a.other} is now history")


def cmd_forget(a):
    m = _svc().memory
    if m.get(a.memory_id) is None:
        sys.exit(f"kbos: no memory {a.memory_id}")
    m.forget(a.memory_id, purge=a.purge)
    print("forgotten" + (" and purged" if a.purge else ""))


def cmd_correct(a):
    m = _svc().memory
    if m.get(a.memory_id) is None:
        sys.exit(f"kbos: no memory {a.memory_id}")
    try:
        d = m.correct(a.memory_id, a.text)       # the owner's own word: the store's default source
    except (KeyError, ValueError) as exc:        # forgotten or rejected: nothing to correct
        sys.exit(f"kbos: {exc.args[0] if exc.args else exc}")
    if d.action == "reject":
        sys.exit(f"kbos: not corrected: {d.reason or 'the new text was refused'}")
    print(f"{d.action}: {d.memory_id} (supersedes {a.memory_id})")


def cmd_index_dates(a):
    """Dates written in your documents (M56): new imports get them; this reads the older ones once."""
    svc = _svc()
    n = svc.knowledge.index_dates(progress=lambda done: print(f"  {done:,} passages read", end="\r"))
    print(f"\nread {n:,} passages; a question about a time (\"in March\", \"last year\") now finds the passages dated then")


def cmd_today(a):
    from ...memory.reports.briefing import render_briefing
    print(render_briefing(_svc().memory.today()))
