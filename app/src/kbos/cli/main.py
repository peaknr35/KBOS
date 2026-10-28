"""`kbos` command line. Each subcommand is a thin call into the same services the API uses.

Main commands: install · doctor · ingest · ask · wiki · graphify · graph · brainstorm · dispatch · monitor · remember · recall · today · eval
Plumbing:      up (start everything) · serve · worker · forget · correct · runs · answer · cancel · retry · mcp
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from ..logging_setup import setup_logging


def _svc():
    from ..services import Services
    return Services()


# ---------------- commands ----------------

def cmd_install(a):
    from .install import run_install
    run_install(interactive=not a.yes)


def cmd_doctor(a):
    from .doctor import run_doctor
    sys.exit(run_doctor(skip_mcp=a.quick))


def cmd_serve(a):
    import uvicorn
    from ..config import get_settings
    s = get_settings()
    uvicorn.run("kbos.api.app:create_app", factory=True, host=a.host or s.server.host, port=a.port or s.server.port, reload=a.reload)


def cmd_up(a):
    from .up import run_up
    run_up(restart=a.restart, open_browser=not a.no_browser, port=a.port)


def cmd_worker(a):
    from ..runtime.worker import run_worker
    run_worker(_svc(), once=a.once)


def cmd_ingest(a):
    svc = _svc()
    target = a.path
    if target == "obsidian":
        target = svc.settings.knowledge.obsidian_vault
        if not target:
            sys.exit("Set [knowledge] obsidian_vault in factory/config/settings.toml first.")
    if target == "notion":
        from ..integrations.notion import ingest_notion
        stats = asyncio.run(ingest_notion(svc))
    else:
        from ..jobs import Job
        with Job(svc, f"Import {target}", unit="files") as job:
            stats = svc.knowledge.ingest_path(target, collection=a.collection,
                                              progress=lambda i, n, f: job.progress(i, current=f, total=n))
            job.progress(stats["files"], force=True)
            job.log(f"{stats['added']} new · {stats['updated']} updated · {stats['unchanged']} unchanged · {len(stats['errors'])} errors")
    print(json.dumps(stats, indent=2))


def cmd_sync(a):
    """Re-import every folder in [knowledge] sync. Unchanged files are skipped without being read (safe to run nightly)."""
    import time
    from pathlib import Path
    from ..storage import activity
    svc = _svc()
    k = svc.settings.knowledge
    if not k.sync:
        sys.exit("No folders to sync. Add [[knowledge.sync]] entries (path = \"...\") to factory/config/settings.toml.")
    from ..jobs import Job
    if a.plan:   # dry run: what would be imported / skipped, per folder and per project — nothing is written
        for src in k.sync:
            if not Path(src.path).exists():
                print(f"{src.path}: not found")
                continue
            t = time.time()
            plan = svc.knowledge.plan(Path(src.path), k.sync_exclude, full=a.full,
                                      progress=lambda d, n: print(f"  … {d:,} folders, {n:,} files scanned", flush=True))
            s = plan.summary()
            print(f"\n{src.path}  ({time.time() - t:.0f}s to plan)\n  import {s['import']:,} files: {s.get('docs', 0):,} docs + "
                  f"{s.get('code', 0):,} code + {s.get('external_docs', 0):,} docs from {s['external_repos']} external repos")
            print(f"  skip: {s.get('code_over_budget', 0):,} code over budget · {s.get('external_code_skipped', 0):,} code in external repos · "
                  f"{s.get('junk', 0):,} junk · {s.get('duplicates', 0):,} duplicates · {s.get('skipped_folders', 0):,} folders not entered")
            top = sorted(plan.per_project.items(), key=lambda kv: -(kv[1]["docs"] + kv[1]["code"] + kv[1]["code_over_budget"]))[:12]
            for proj, c in top:
                print(f"    {proj[:46]:46} {c['docs']:>7,} docs {c['code']:>6,} code" + (f"  (+{c['code_over_budget']:,} over budget)" if c["code_over_budget"] else ""))
            for e in plan.external[:8]:
                print(f"    external: {e}")
            if len(plan.external) > 8:
                print(f"    … {len(plan.external) - 8} more external repos")
        return
    totals = {"files": 0, "added": 0, "updated": 0, "errors": 0}
    with Job(svc, "Sync", unit="files") as job:
        for n, src in enumerate(k.sync, 1):
            t = time.time()
            where = f"folder {n}/{len(k.sync)} {src.path}"
            try:
                s = svc.knowledge.ingest_path(src.path, collection=src.collection, exclude=k.sync_exclude, full=a.full,
                                              progress=lambda i, total, f: job.progress(i, current=f"{where} · {f}", total=total))
            except FileNotFoundError:
                print(f"{src.path}: not found, skipped")
                job.log(f"{src.path}: not found, skipped")
                continue
            for key in ("files", "added", "updated"):
                totals[key] += s[key]
            totals["errors"] += len(s["errors"])
            plan = getattr(svc.knowledge, "last_plan", None)          # deleted, now-skipped, or no longer in the plan
            removed = svc.knowledge.prune(src.path, k.sync_exclude, keep=plan.keep if plan else None)
            if plan:
                job.log(f"{src.path}: plan {plan.summary()}")
            totals["removed"] = totals.get("removed", 0) + removed
            line = (f"{src.path}: {s['files']} files · {s['added']} new · {s['updated']} updated · {removed} removed · "
                    f"{len(s['errors'])} errors · {time.time() - t:.0f}s")
            print(line, flush=True)
            job.log(line)
        missing = svc.knowledge.relabel(only_missing=True, progress=lambda i, total, f: job.progress(i, current=f"labelling · {f}", total=total))
        totals["relabelled"] = missing["relabelled"]  # files imported by older versions
        try:   # connected services (connectors/sync.py) and this computer's profile ride along with every sync
            from ..connectors.sync import sync_all
            for r in asyncio.run(sync_all(svc)):
                line = f"connector {r['connector']}: {r.get('resources', 0)} resources · {r.get('tools', 0)} tool results" + (
                    f" · {'; '.join(r['errors'])[:200]}" if r.get("errors") else "")
                print(line, flush=True)
                job.log(line)
            from ..computer import scan
            scan(svc)
        except Exception as exc:  # noqa: BLE001 - folders are the main job; a connector problem is reported, not fatal
            job.log(f"connectors/computer: {exc}")
    if svc.embedder.available:   # semantic memory on: embed the new/changed passages (after the Sync job released its lock)
        from ..providers.embeddings import embed_pending
        totals["embedded"] = embed_pending(svc).get("embedded", 0)
    activity(svc.db.conn, "ingest", f"Sync: {totals['added']} new, {totals['updated']} updated across {len(k.sync)} folders", totals)
    print(f"Done: {totals}")


def cmd_projects(a):
    svc = _svc()
    if a.relabel:
        from ..jobs import Job
        with Job(svc, "Label documents by project", unit="documents") as job:
            r = svc.knowledge.relabel(progress=lambda i, n, t: job.progress(i, current=t, total=n))
            job.log(f"{r['relabelled']} of {r['documents']} documents (re)labelled")
        print(f"Labels: {r}")
    for p in svc.knowledge.projects(a.limit):
        print(f"{p['last_change'][:10]}  {p['project'][:44]:44} {p['files']:>6} files  latest: {(p['recent'][0]['title'] if p['recent'] else '')[:50]}")


def cmd_ask(a):
    from ..knowledge.answer import answer_stream
    svc = _svc()

    async def go():
        async for ev in answer_stream(svc, a.question, provider=a.provider, use_web=not a.no_web):
            if ev["type"] == "delta":
                print(ev["text"], end="", flush=True)
            elif ev["type"] == "status":
                print(f"  · {ev['message']}", file=sys.stderr)
            elif ev["type"] == "done":
                print()
                for c in ev.get("citations", []):
                    print(f"  [{c['id']}] {c['title']} — {c['location']}", file=sys.stderr)
    asyncio.run(go())


def cmd_graphify(a):
    from ..config import get_settings
    from ..graphify import build
    svc = _svc() if a.infer else None
    last = [0.0]

    def progress(done, total, current):
        import time
        if time.time() - last[0] > 2:
            last[0] = time.time()
            print(f"  {done}/{total}  {current}", file=sys.stderr)
    r = build(a.folder, get_settings(), name=a.name, project_copy=not a.no_project_copy, exclude=a.exclude,
              infer=a.infer, max_cost=a.max_cost, svc=svc, progress=progress)
    print(f"Graph {r['name']}: {r['nodes']:,} nodes, {r['edges']:,} edges ({r['extracted'] / max(r['edges'], 1):.0%} extracted), "
          f"{r['communities']} communities · {r['files']} files, {r['parsed']} parsed, {r['cached']} unchanged · {r['seconds']:.1f}s")
    print(f"  {r['out']}")
    if r["copy"]:
        print(f"  {r['copy']}")
    if not a.quiet:
        print()
        print(r["report"])


def cmd_graph(a):
    from ..config import get_settings
    from ..graphify import find_graph, list_graphs
    from ..graphify import query as q
    if a.action == "list":
        for n, info in list_graphs(get_settings()).items():
            print(f"{n:40} {info['nodes']:>6} nodes {info['edges']:>7} edges  {info['built_at']}  {info['root']}")
        return
    g = q.load(find_graph(get_settings(), a.graph))
    try:
        if a.action == "explain":
            r = q.explain(g, " ".join(a.terms))
            text = q.explain_text(r)
        elif a.action == "path":
            if len(a.terms) != 2:
                sys.exit('path needs two names: kbos graph path "A" "B"')
            r = q.path(g, a.terms[0], a.terms[1])
            text = q.path_text(r)
        else:
            r = q.ask(g, " ".join(a.terms), max_nodes=a.max_nodes)
            text = q.ask_text(r)
    except LookupError as e:
        sys.exit(str(e))
    print(json.dumps(r, indent=1, ensure_ascii=False) if a.json else text)


def cmd_wiki(a):
    svc = _svc()
    w = svc.wiki
    if a.action == "status":
        pages = w.pages()
        print(f"Wiki: {w.root}  ·  {len(pages)} pages")
        for t in ("project", "entity", "concept", "source", "answer", "overview"):
            n = sum(p["type"] == t for p in pages)
            if n:
                print(f"  {t:9} {n}")
    elif a.action == "log":
        for e in w.log_entries(15):
            print(f"[{e['date']}] {e['op']:7} {e['title']}")
    elif a.action == "lint":
        issues = w.lint()
        w.log("lint", f"{issues['total']} issues")
        print(json.dumps(issues, indent=2, ensure_ascii=False))
    elif a.action == "build":
        from ..wiki.compile import build
        r = asyncio.run(build(svc, max_cost=a.max_cost or 5.0, phases=a.phases, concurrency=max(1, a.concurrency),
                              skip=tuple(a.skip or ())))
        print(f"Done: {r}  ·  {len(svc.wiki.pages())} pages in {svc.wiki.root}")
    else:  # compile
        from ..wiki.compile import candidates, compile_document
        exists = a.target and svc.db.conn.execute("SELECT 1 FROM documents WHERE id=?", (a.target,)).fetchone()
        ids = [a.target] if exists else candidates(svc, a.collection, a.include_code, a.limit, under=a.target)
        if not ids:
            print("Nothing to compile: every matching source is already in the wiki and unchanged.")
            return

        async def go():
            spent = 0.0
            for i, d in enumerate(ids, 1):
                if a.max_cost and spent >= a.max_cost:
                    print(f"Stopped: reached --max-cost ${a.max_cost:.2f}")
                    break
                r = await compile_document(svc, d, force=a.force or bool(exists), provider=a.provider)
                spent += (r.get("usage") or {}).get("cost_usd") or 0.0
                pages = ", ".join(p["title"] for p in r.get("pages", []))
                print(f"[{i}/{len(ids)}] {r['status']:9} {r['document']}" + (f"  →  {pages}" if pages else ""))
                for c in r.get("contradictions", []):
                    print(f"    ⚠ {c}")
                if r.get("warning"):
                    print(f"    ! {r['warning']}")
            print(f"Done. Model cost ≈ ${spent:.4f}  ·  pages in {svc.wiki.root}")
        asyncio.run(go())


def cmd_claims(a):
    from ..memory import claims
    svc = _svc()
    conn = svc.db.conn
    if a.action == "build":
        print(json.dumps(svc.memory.build_claims(), indent=2))
    elif a.action == "recheck":
        print(json.dumps(svc.memory.recheck_conflicts(), indent=2))
    elif a.action in ("approve", "reject"):
        if not a.id:
            sys.exit("usage: kbos claims approve|reject <claim-id>")
        c = claims.set_status(conn, a.id, "approved" if a.action == "approve" else "rejected")
        claims.publish(conn, note=f"claim {a.action}d by you")
        print(f"{c['status']}: {c['statement']}" if c else "no such claim")
    else:
        for c in claims.list_claims(conn, status=a.status):
            print(f"{c['id']}  {c['status']:13} r{c['revision']} · {len(c['sources'])} sources · {c['min_trust']:6} {c['statement'][:90]}")


def cmd_decide(a):
    from ..memory.decisions import render
    dec = _svc().decisions
    if a.action == "add":
        if not a.args:
            sys.exit('usage: kbos decide add "<title>" --conclusion … [--assume …] [--flips-if …] [--review 30d]')
        d = dec.record(" ".join(a.args), a.conclusion or "", question=a.question or "", options=a.option or [],
                       assumptions=a.assume or [], flips_if=a.flips_if or [], review=a.review)
    elif a.action in ("show", "confirm", "outcome"):
        if not a.args or (a.action == "outcome" and len(a.args) < 2):
            sys.exit(f"usage: kbos decide {a.action} <decision-id>" + (' "how it turned out"' if a.action == "outcome" else ""))
        d = {"show": lambda: dec.get(a.args[0]), "confirm": lambda: dec.confirm(a.args[0]),
             "outcome": lambda: dec.outcome(a.args[0], " ".join(a.args[1:]))}[a.action]()
        if d is None:
            sys.exit("no such decision")
    else:
        items = dec.due() if a.due else dec.list(status=a.status)
        print("\n\n".join(render(d) for d in items) or ("No decisions due for review." if a.due else "No decisions recorded yet."))
        return
    print(render(d))


def cmd_release(a):
    from ..memory import claims
    conn = _svc().db.conn
    if a.action == "publish":
        r = claims.publish(conn, note="published by you")
        print(f"v{r['version']}{' (unchanged)' if r['unchanged'] else ''}: {len(r['manifest'])} approved claims")
    elif a.action == "rollback":
        print(f"active: v{claims.rollback(conn)['version']}")
    elif a.action == "activate":
        print(f"active: v{claims.activate(conn, int(a.version))['version']}")
    else:
        for r in claims.list_releases(conn):
            print(f"{'*' if r['active'] else ' '} v{r['version']:<4} {r['claims']:>4} claims  {r['created_at'][:16]}  {r['note']}")


def cmd_import_memory(a):
    """Seed KBOS's memory from a Claude memory export or a Perplexity data export (see memory/importers.py)."""
    from pathlib import Path
    from ..jobs import Job
    from ..memory.importers import run_import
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
    from ..tools.plugins import listing
    for p in listing():
        state = "on " if p["enabled"] else "off"
        why = f" — missing {', '.join(p['missing_env'])} in .env" if p.get("missing_env") else (f" — error: {p['error']}" if p.get("error") else "")
        print(f"[{state}] {p['name']}: {p.get('description', '')}{why}")
        for t in p["tools"]:
            print(f"        {t['name']}{'  (needs approval)' if t['side_effect'] else ''}")


def cmd_embed(a):
    from ..providers.embeddings import embed_pending, estimate
    svc = _svc()
    est = estimate(svc, include_code=a.include_code)
    if not est["available"]:
        sys.exit("Semantic memory is off: set [models] embedding = \"ollama/nomic-embed-text\" (or openai/text-embedding-3-small) "
                 "in factory/config/settings.toml, and make sure that provider works.")
    print(f"{est['model']}: {est['chunks']:,} passages + {est['memories']:,} memories to embed, ≈{est['tokens']:,} tokens, "
          f"≈${est['cost_usd']:.2f}")
    if a.dry_run:
        return
    print(json.dumps(embed_pending(svc, include_code=a.include_code, limit=a.limit), indent=2))


def cmd_sleep(a):
    from ..neuro.sleep import consolidate
    print(json.dumps(asyncio.run(consolidate(_svc(), use_llm=not a.no_llm)), indent=2))


def cmd_trust(a):
    _svc().memory.set_trust(a.memory_id, a.level)
    print(f"{a.memory_id}: trust {a.level}")


def cmd_remember(a):
    d = _svc().memory.remember(a.text, kind=a.kind, pinned=a.pin)
    print(f"{d.action}: {d.memory_id or ''} {d.reason}")


def cmd_recall(a):
    m = _svc().memory
    items = m.recent(days=a.days) if a.recent or not a.query else m.search(" ".join(a.query), limit=a.limit)
    for it in items:
        flag = "*" if it["pinned"] else " "
        print(f"{flag} {it['id']}  [{it['kind']}] {it['content']}  ({it['created_at'][:10]}, {it['status']})")
    if not items:
        print("(nothing found)")


def cmd_forget(a):
    _svc().memory.forget(a.memory_id, purge=a.purge)
    print("forgotten" + (" and purged" if a.purge else ""))


def cmd_correct(a):
    d = _svc().memory.correct(a.memory_id, a.text)
    print(f"{d.action}: {d.memory_id} (supersedes {a.memory_id})")


def cmd_today(a):
    from ..memory.briefing import render_briefing
    print(render_briefing(_svc().memory.today()))


def cmd_brainstorm(a):
    from ..runtime.director import brainstorm
    svc = _svc()
    spec = asyncio.run(brainstorm(svc, a.idea, provider=a.provider))
    path = a.out or "spec.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(spec)
    print(spec)
    print(f"\nSaved to {path}. Edit it, then: kbos dispatch {path}")


def cmd_dispatch(a):
    from ..runtime.scheduler import create_run
    svc = _svc()
    from ..runtime.schemas import delegatable
    with open(a.spec, encoding="utf-8") as f:
        spec = f.read()
    missing = [] if a.force else delegatable(spec)
    if missing:
        print("BOUNCE: this spec isn't ready to delegate. Missing:")
        for i, m in enumerate(missing, 1):
            print(f"  {i}. {m}")
        print(f"Edit {a.spec} and dispatch again (or --force to send it as is).")
        sys.exit(2)
    run = create_run(svc, goal=a.goal or spec.splitlines()[0].lstrip("# ").strip(), spec=spec,
                     persona=a.persona, provider=a.provider, approved=True, budget_tokens=a.budget, model=a.model)
    print(f"queued {run['id']}  ->  kbos monitor {run['id']}   (needs a running `kbos worker`)")


def cmd_monitor(a):
    from ..runtime.monitor import monitor
    monitor(_svc(), a.run_id, follow=not a.no_follow)


def cmd_runs(a):
    from ..runtime.scheduler import list_runs
    for r in list_runs(_svc(), limit=a.limit):
        print(f"{r['id']}  {r['status']:<15} {r['stage']:<13} {r['goal'][:70]}")


def cmd_answer(a):
    from ..runtime.scheduler import answer_task
    answer_task(_svc(), a.run_id, a.answer, task_id=a.task)
    print("answered")


def cmd_revise(a):
    from ..runtime.scheduler import revise_run
    run = revise_run(_svc(), a.run_id, a.feedback)
    print(f"revising {a.run_id} ({run['status']})  ->  kbos monitor {a.run_id}   (needs a running `kbos worker`)")


def cmd_connect(a):
    from ..config import ConnectorCfg
    from .. import connectors as C
    from ..connectors.client import ConnectorError
    svc = _svc()
    s = svc.settings
    try:
        if a.action == "list":
            rows = C.status(s)
            if not rows:
                print("No connectors yet. `kbos connect import` (from Claude) or `kbos connect add <name> --url … | --command …`")
            for r in rows:
                state = r["blocked"] or r["error"] or ("ok" if r["checked_at"] else "not tested")
                print(f"{r['name']:<18} {r['transport']:<5} {r['tools']:>3} tools ({r['read_only_tools']} read-only) · "
                      f"{r['resources']} resources · {'sync' if r['sync'] else 'no sync'} · {state}")
        elif a.action == "add":
            cfg = ConnectorCfg(name=a.name, transport="http" if a.url else "stdio", url=a.url or "", command=a.command or "",
                               args=a.arg or [], env_keys=a.env or [], headers=dict(h.split("=", 1) for h in a.header or []),
                               approval="all" if a.ask_always else "auto", desktop=a.desktop, local=True if a.local else None,
                               sync_resources=["*"] if a.sync_resources else [])
            C.add(s, cfg)
            print(f"added {cfg.name}; testing…")
            info = asyncio.run(C.test(s, cfg.name))
            print(f"{cfg.name}: {len(info['tools'])} tools, {len(info['resources'])} resources")
        elif a.action == "remove":
            C.remove(s, a.name)
            print(f"removed {a.name}")
        elif a.action in ("on", "off"):
            C.update(s, a.name, enabled=a.action == "on")
            print(f"{a.name} {'on' if a.action == 'on' else 'off'}")
        elif a.action == "test":
            info = asyncio.run(C.test(s, a.name))
            print(f"{a.name}: {len(info['tools'])} tools, {len(info['resources'])} resources")
        elif a.action == "tools":
            info = C.cached(s, a.name) or asyncio.run(C.test(s, a.name))
            for t in info["tools"]:
                print(f"  {C.tool_name(a.name, t['name']):<40} {'read-only' if t['read_only'] else 'asks you'}  {t['description'][:80]}")
            for r in info["resources"]:
                print(f"  resource {r['uri']}  {r['name']}")
        elif a.action == "sync":
            from ..connectors.sync import sync
            r = asyncio.run(sync(svc, a.name))
            print(f"{a.name}: {r['resources']} resources · {r['tools']} tool results · {r['updated']} changed"
                  + (f" · errors: {'; '.join(r['errors'])}" if r["errors"] else ""))
        elif a.action == "import":
            from ..connectors.importer import apply, preview
            rows = preview(s)
            if not rows:
                print("No MCP servers found in your Claude Code / Claude Desktop configs.")
                return
            for r in rows:
                secrets = f" · {len(r['secrets_in_file'])} secret(s) in the file" if r["secrets_in_file"] else ""
                print(f"{r['name']:<18} {r['from']:<15} {r['transport']:<5} {r['status']:<12} {r['note']}{secrets}")
            if not a.yes:
                print("\nNothing saved. Re-run with --yes to add them" + (" (and --move-secrets to put file secrets into .env)" if any(
                    r["secrets_in_file"] for r in rows) else "") + ".")
                return
            added = apply(s, names=[a.name] if a.name else None, move_secrets=a.move_secrets)
            print(f"added: {', '.join(added) or 'nothing new'}" + ("  ·  test them with `kbos connect test <name>`" if added else ""))
    except (KeyError, ValueError, ConnectorError) as exc:
        sys.exit(str(exc).strip("'\""))


def cmd_computer(a):
    from .. import computer
    svc = _svc()
    if a.action == "access":
        if a.level not in ("read", "commands", "full"):
            sys.exit("kbos computer access read|commands|full")
        _set_setting("computer", "access", a.level)
        print(f"computer access: {a.level}" + {"read": " (learn only)", "commands": " (safe commands run; anything else asks you)",
                                                 "full": " (commands + desktop-control connectors; every action asks you)"}[a.level])
    elif a.action == "scan":
        p = computer.scan(svc)
        print(f"Saved '{p['document']}': {len(p['drives'])} drives · {len(p['projects'])} projects · {len(p['git_repos'])} git repos · "
              f"{len(p['apps'])} apps · {len(p['dev_tools'])} dev tools")
    elif a.action == "suggest":
        rows = computer.suggest(svc)
        if not rows:
            print("Nothing new to suggest: your folders are already synced.")
        for r in rows:
            print(f"  {r['path']:<50} {r['files']:,}{'+' if r['more'] else ''} files")
        if rows:
            print('\nAdd the ones you want to factory/config/settings.toml:\n  [[knowledge.sync]]\n  path = "<folder>"\nthen `kbos sync`.')
    else:  # show
        print(computer.render(computer.profile(svc)))


def _set_setting(section: str, key: str, value: str, path=None) -> None:
    """Set one `key = "value"` in a [section] of the personal settings.toml (added if missing)."""
    import re as _re
    from ..config import settings_file
    f = path or settings_file()
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    head = _re.search(rf"^\[{section}\]\s*$", text, _re.M)
    line = f'{key} = "{value}"'
    if not head:
        text = text.rstrip() + f"\n\n[{section}]\n{line}\n"
    else:
        start = head.end()
        nxt = _re.search(r"^\[", text[start:], _re.M)
        end = start + nxt.start() if nxt else len(text)
        body = text[start:end]
        if _re.search(rf"^{key}\s*=.*$", body, _re.M):
            body = _re.sub(rf"^{key}\s*=.*$", line, body, count=1, flags=_re.M)
        else:
            body = "\n" + line + body
        text = text[:start] + body + text[end:]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def cmd_grade(a):
    import os
    from ..runtime import rubrics
    svc = _svc()
    if a.rubric == "list":
        print("\n".join(rubrics.list_rubrics()))
        return
    if not a.target:
        sys.exit("give a file or a run id to grade")
    body = open(a.target, encoding="utf-8").read() if os.path.isfile(a.target) else rubrics.run_report(svc, a.target)
    print(asyncio.run(rubrics.grade(svc, a.rubric, body, provider=a.provider)))


def _card_line(c: dict) -> str:
    who = f"  → {c['assignee']}" if c.get("assignee") else ""
    labels = f"  ({', '.join(c['labels'])})" if c["labels"] else ""
    return f"{c['id']}  {c['title'][:70]}{who}{labels}" + (f"  run {c['run_id']}" if c.get("run_id") else "")


def cmd_board(a):
    from ..board import STATUSES
    cards = _svc().board.list(status=a.status, person="you" if a.mine else None)
    for st in ([a.status] if a.status else STATUSES):
        group = [c for c in cards if c["status"] == st]
        if group or not a.status:
            print(f"\n{st.upper()} ({len(group)})")
            for c in group[: 50 if st != "done" else 10]:
                print("  " + _card_line(c))


def cmd_task(a):
    from ..board import AGENT_READY, BoardError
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
    from ..board import BoardError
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
    from ..runtime.scheduler import cancel_run
    cancel_run(_svc(), a.run_id)
    print("canceled")


def cmd_retry(a):
    from ..runtime.scheduler import retry_task
    retry_task(_svc(), a.task_id)
    print("requeued")


def cmd_eval(a):
    from ..evals.runner import print_report, run_evals
    if a.action == "golden":
        return _golden(a)
    if a.golden:
        from ..evals import golden
        try:
            report = asyncio.run(golden.run(_svc(), provider=a.provider, only=a.only, label=a.label))
        except FileNotFoundError as exc:
            sys.exit(str(exc))
        print_report(report)
        print(f"  average score {report['summary']['avg_score']:.0%} (share of checks passed per question)")
        return
    report = asyncio.run(run_evals(_svc(), label=a.label, provider=a.provider, only=a.only))
    print_report(report)


def _golden(a):
    from ..evals import golden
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
    from ..runtime.maintenance import run_maintenance
    print(json.dumps(run_maintenance(_svc()), indent=2))


def cmd_store(a):
    from .. import storage_remote as sr
    if a.action == "init":
        gone = sr.missing()
        if sr.crypto.KEY_ENV not in gone:
            print("KBOS_STORAGE_KEY is already set in .env — keeping it (it is never shown). Back it up somewhere safe.")
        else:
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
        from ..jobs import Job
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


def cmd_mcp(a):
    from ..mcp import serve_stdio
    serve_stdio(_svc())


def cmd_google_auth(a):
    from ..integrations.google import interactive_auth
    interactive_auth(_svc().settings)


# ---------------- parser ----------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kbos", description="Knowledgebase Operation System")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("install", help="first-run setup: settings, .env, database")
    s.add_argument("-y", "--yes", action="store_true", help="non-interactive")
    s.set_defaults(fn=cmd_install)

    s = sub.add_parser("doctor", help="check setup, keys (names only), database, server, MCP, embeddings, nightly sync")
    s.add_argument("--quick", action="store_true", help="skip the MCP start-up test")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("serve", help="run the API + dashboard")
    s.add_argument("--host"); s.add_argument("--port", type=int); s.add_argument("--reload", action="store_true")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("up", help="start everything (dashboard + worker) in one process and open the browser")
    s.add_argument("--restart", action="store_true", help="stop any running KBOS first (use after updates)")
    s.add_argument("--no-browser", action="store_true"); s.add_argument("--port", type=int)
    s.set_defaults(fn=cmd_up)

    s = sub.add_parser("worker", help="run the background worker (claims research tasks)")
    s.add_argument("--once", action="store_true", help="process available tasks then exit")
    s.set_defaults(fn=cmd_worker)

    s = sub.add_parser("ingest", help="import a folder/file (notes, pdf, code), 'obsidian', or 'notion'")
    s.add_argument("path")
    s.add_argument("--collection", choices=["main", "reference"],
                   help="default: auto (_archive/ and references/ folders → reference, everything else → main)")
    s.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("ask", help="ask a grounded question")
    s.add_argument("question"); s.add_argument("--provider"); s.add_argument("--no-web", action="store_true")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("remember", help="save a memory")
    s.add_argument("text"); s.add_argument("--kind", default="note",
                                          choices=["preference", "fact", "commitment", "decision", "note", "thread"])
    s.add_argument("--pin", action="store_true"); s.set_defaults(fn=cmd_remember)

    s = sub.add_parser("recall", help="search or list recent memories")
    s.add_argument("query", nargs="*"); s.add_argument("--recent", action="store_true")
    s.add_argument("--days", type=int, default=7); s.add_argument("--limit", type=int, default=10)
    s.set_defaults(fn=cmd_recall)

    s = sub.add_parser("claims", help="claims: statements >= 2 independent memories agree on (list | build | approve | reject)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "build", "recheck", "approve", "reject"])
    s.add_argument("id", nargs="?"); s.add_argument("--status"); s.set_defaults(fn=cmd_claims)

    s = sub.add_parser("decide", help="decision records: what you decided, assuming what, what would change it, how it went "
                                      "(list | add | show | confirm | outcome)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "show", "confirm", "outcome"])
    s.add_argument("args", nargs="*", help="add: title · show/confirm: id · outcome: id + what happened")
    s.add_argument("--conclusion"); s.add_argument("--question")
    s.add_argument("--option", action="append"); s.add_argument("--assume", action="append", help="a premise it rests on (repeat)")
    s.add_argument("--flips-if", action="append", help="what would change the decision (repeat)")
    s.add_argument("--review", help="when to revisit: 30d, 2w, 3m or YYYY-MM-DD")
    s.add_argument("--due", action="store_true", help="list: only decisions due for review")
    s.add_argument("--status", choices=["open", "decided", "reviewed"]); s.set_defaults(fn=cmd_decide)

    s = sub.add_parser("release", help="versioned releases of approved claims (list | publish | activate V | rollback)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "publish", "activate", "rollback"])
    s.add_argument("version", nargs="?"); s.set_defaults(fn=cmd_release)

    s = sub.add_parser("import-memory", help="seed memory from a Claude memory export folder or a Perplexity data export folder")
    s.add_argument("path"); s.add_argument("--dry-run", action="store_true", help="only count what would be imported")
    s.set_defaults(fn=cmd_import_memory)

    s = sub.add_parser("handoff", help="end-of-day note: tomorrow's `kbos today` starts with it")
    s.add_argument("note"); s.set_defaults(fn=cmd_handoff)

    s = sub.add_parser("plugins", help="list app/plugins/ — which are on, which .env keys are missing")
    s.set_defaults(fn=cmd_plugins)

    s = sub.add_parser("embed", help="semantic memory: embed passages + memories that have no vector yet (shows cost first)")
    s.add_argument("--dry-run", action="store_true", help="only show how much there is and the estimated cost")
    s.add_argument("--include-code", action="store_true"); s.add_argument("--limit", type=int)
    s.set_defaults(fn=cmd_embed)

    s = sub.add_parser("sleep", help="consolidate now: synapses, auto-tags, insights, claims (never edits memories)")
    s.add_argument("--no-llm", action="store_true", help="skip the cheap-model synthesis step"); s.set_defaults(fn=cmd_sleep)

    s = sub.add_parser("trust", help="vouch for a memory (sets its trust level)")
    s.add_argument("memory_id"); s.add_argument("level", nargs="?", default="high", choices=["high", "medium", "low"])
    s.set_defaults(fn=cmd_trust)

    s = sub.add_parser("forget", help="forget a memory"); s.add_argument("memory_id")
    s.add_argument("--purge", action="store_true", help="hard delete instead of hide"); s.set_defaults(fn=cmd_forget)

    s = sub.add_parser("correct", help="correct a memory (keeps lineage)")
    s.add_argument("memory_id"); s.add_argument("text"); s.set_defaults(fn=cmd_correct)

    s = sub.add_parser("today", help="start-of-day briefing"); s.set_defaults(fn=cmd_today)

    s = sub.add_parser("brainstorm", help="turn a rough idea into a short spec")
    s.add_argument("idea"); s.add_argument("--out"); s.add_argument("--provider"); s.set_defaults(fn=cmd_brainstorm)

    s = sub.add_parser("dispatch", help="send a spec to background workers")
    s.add_argument("spec"); s.add_argument("--goal"); s.add_argument("--persona", default="researcher")
    s.add_argument("--provider"); s.add_argument("--budget", type=int, help="token budget for the run (default [runtime] default_budget_tokens)")
    s.add_argument("--model", help="model id for this run (default: the provider's model)")
    s.add_argument("--force", action="store_true", help="send it even if the spec misses a done-state, constraints or questions")
    s.set_defaults(fn=cmd_dispatch)

    s = sub.add_parser("revise", help="rewrite a finished run's report with your feedback (re-verified; the old version stays)")
    s.add_argument("run_id"); s.add_argument("feedback"); s.set_defaults(fn=cmd_revise)

    s = sub.add_parser("board", help="the shared board: Inbox → Next → Doing → Waiting → Done, for people and agents")
    s.add_argument("--status", choices=["inbox", "next", "doing", "waiting", "done"]); s.add_argument("--mine", action="store_true")
    s.set_defaults(fn=cmd_board)

    s = sub.add_parser("task", help="board cards: add <title> | show|move|comment|assign|ready|share|context <id> | from-insight <n>")
    s.add_argument("action", choices=["add", "show", "move", "comment", "assign", "ready", "share", "context", "from-insight"])
    s.add_argument("args", nargs="+")
    s.add_argument("--deliverable", default="report", choices=["report", "brief", "table", "presentation", "decision", "recap"],
                   help="what the agent should produce (decision drafts a decision record; recap = meeting notes)")
    s.add_argument("--rubric", action="append", help="grade the result against factory/rubrics/<name> (repeatable)")
    s.add_argument("--brief", help="what and why; bullets = questions; a 'Constraints:' line then bullets")
    s.add_argument("--done-when", help="testable done-state (needed before an agent takes it)")
    s.add_argument("--to", help="assign to a person or agent"); s.add_argument("--agent", action="store_true", help="tag agent-ready")
    s.add_argument("--next", action="store_true", help="put it in Next (with --agent: an agent starts now)")
    s.set_defaults(fn=cmd_task)

    s = sub.add_parser("people", help="who is on the board: list | add <name> | token <name> | revoke <name>")
    s.add_argument("action", choices=["list", "add", "token", "revoke"], nargs="?", default="list"); s.add_argument("name", nargs="?")
    s.add_argument("--agent", metavar="PERSONA", help="add an agent that runs as this KBOS persona ('' = external AI)")
    s.add_argument("--contact", help="email or phone for share links (stays local)")
    s.add_argument("--role", default="member", choices=["member", "viewer"]); s.set_defaults(fn=cmd_people)

    s = sub.add_parser("connect", help="connectors: any MCP server as KBOS tools + knowledge (list|add|remove|on|off|test|tools|sync|import)")
    s.add_argument("action", choices=["list", "add", "remove", "on", "off", "test", "tools", "sync", "import"], nargs="?", default="list")
    s.add_argument("name", nargs="?")
    s.add_argument("--url", help="HTTP (streamable) MCP server URL"); s.add_argument("--command", help="local (stdio) server command")
    s.add_argument("--arg", action="append", help="argument for --command (repeatable)")
    s.add_argument("--env", action="append", help=".env variable name to pass to a local server (repeatable)")
    s.add_argument("--header", action="append", help='HTTP header, e.g. "Authorization=Bearer ${MY_TOKEN}" (value from .env)')
    s.add_argument("--ask-always", action="store_true", help="every call waits for your approval (default: read-only tools run)")
    s.add_argument("--desktop", action="store_true", help="it controls mouse/keyboard/apps (needs computer access full)")
    s.add_argument("--local", action="store_true", help="an HTTP server on this machine (allowed at privacy level local)")
    s.add_argument("--sync-resources", action="store_true", help="read its resources into your knowledge on every sync")
    s.add_argument("--yes", action="store_true", help="import: actually add them (default: preview only)")
    s.add_argument("--move-secrets", action="store_true", help="import: write secrets found in Claude's config into .env")
    s.set_defaults(fn=cmd_connect)

    s = sub.add_parser("computer", help="this computer: show | scan | suggest | access read|commands|full")
    s.add_argument("action", choices=["show", "scan", "suggest", "access"], nargs="?", default="show"); s.add_argument("level", nargs="?")
    s.set_defaults(fn=cmd_computer)

    s = sub.add_parser("grade", help="grade a file or a run's report against a rubric in factory/rubrics/ (`kbos grade list`)")
    s.add_argument("rubric"); s.add_argument("target", nargs="?"); s.add_argument("--provider"); s.set_defaults(fn=cmd_grade)

    s = sub.add_parser("monitor", help="watch a run live"); s.add_argument("run_id")
    s.add_argument("--no-follow", action="store_true"); s.set_defaults(fn=cmd_monitor)

    s = sub.add_parser("runs", help="list recent runs"); s.add_argument("--limit", type=int, default=15)
    s.set_defaults(fn=cmd_runs)

    s = sub.add_parser("answer", help="answer a worker's question / approve a spec")
    s.add_argument("run_id"); s.add_argument("answer"); s.add_argument("--task"); s.set_defaults(fn=cmd_answer)

    s = sub.add_parser("cancel", help="cancel a run"); s.add_argument("run_id"); s.set_defaults(fn=cmd_cancel)
    s = sub.add_parser("retry", help="requeue a failed task"); s.add_argument("task_id"); s.set_defaults(fn=cmd_retry)

    s = sub.add_parser("eval", help="run evals (synthetic cases, or --golden: real questions on your own library)")
    s.add_argument("action", choices=["run", "golden"]); s.add_argument("sub", nargs="?", choices=["list", "add", "draft"], default="list")
    s.add_argument("--label", default=""); s.add_argument("--provider"); s.add_argument("--only")
    s.add_argument("--golden", action="store_true", help="run: your golden set (data/evals/golden.yaml) against your real library")
    s.add_argument("--question"); s.add_argument("--doc", action="append", help="golden add: the answer must cite this document (title part)")
    s.add_argument("--fact", action="append", help="golden add: the answer must contain this"); s.add_argument("--abstain", action="store_true")
    s.add_argument("--n", type=int, default=25); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_eval)

    s = sub.add_parser("sync", help="re-import the folders in [knowledge] sync (new/changed files only)")
    s.add_argument("--plan", action="store_true", help="dry run: show what would be imported and skipped, write nothing")
    s.add_argument("--full", action="store_true", help="re-read every folder (ignore the saved folder listings)")
    s.set_defaults(fn=cmd_sync)

    s = sub.add_parser("projects", help="your projects, most recently changed first (labels from folders)")
    s.add_argument("--limit", type=int, default=40)
    s.add_argument("--relabel", action="store_true", help="recompute every file's project label first")
    s.set_defaults(fn=cmd_projects)

    s = sub.add_parser("wiki", help="the LLM-maintained wiki: status | compile | lint | log")
    s.add_argument("action", choices=["status", "compile", "build", "lint", "log"],
                   help="build = compile every project's key docs (A) and then all your own docs (B), as one job")
    s.add_argument("--phases", default="AB", help="build: A = project map, B = all own docs (default AB)")
    s.add_argument("target", nargs="?", help="compile: a document id, or a folder path prefix (default: next uncompiled sources)")
    s.add_argument("--limit", type=int, default=10, help="compile at most N sources (default 10)")
    s.add_argument("--max-cost", type=float, default=0.0, help="stop once model cost reaches this many dollars")
    s.add_argument("--collection", choices=["main", "reference"], default="main")
    s.add_argument("--include-code", action="store_true", help="also compile code files (off: code is better read raw)")
    s.add_argument("--force", action="store_true", help="recompile even if the source is unchanged")
    s.add_argument("--concurrency", type=int, default=4,
                   help="build: sources compiled at the same time in phase B (default 4; more = faster, same cost)")
    s.add_argument("--skip", action="append", metavar="FOLDER",
                   help="build: leave out sources under this folder (repeat; * = any characters in one folder name)")
    s.add_argument("--provider"); s.set_defaults(fn=cmd_wiki)

    s = sub.add_parser("graphify", help="map a project folder into a queryable knowledge graph (graph.json, GRAPH_REPORT.md, graph.html)")
    s.add_argument("folder", nargs="?", default=".")
    s.add_argument("--name", help="graph name (default: the folder's name)")
    s.add_argument("--exclude", action="append", metavar="FOLDER", help="also skip folders with this name (repeat)")
    s.add_argument("--no-project-copy", action="store_true", help="don't write <folder>/graphify-out/ (data/graphs/ only)")
    s.add_argument("--infer", action="store_true", help="add a model layer: concepts and links between files, labelled INFERRED")
    s.add_argument("--max-cost", type=float, default=1.0, help="--infer: stop at this many dollars (default 1.00)")
    s.add_argument("--quiet", action="store_true", help="don't print the report")
    s.set_defaults(fn=cmd_graphify)

    s = sub.add_parser("graph", help="query a project graph: explain <name> | path <a> <b> | ask <question> | list")
    s.add_argument("action", choices=["explain", "path", "ask", "list"])
    s.add_argument("terms", nargs="*")
    s.add_argument("--graph", help="graph name, folder, or graph.json (default: the folder you're in, else the last built)")
    s.add_argument("--max-nodes", type=int, default=40, help="ask: size of the returned subgraph")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_graph)

    s = sub.add_parser("maintenance", help="apply retention policy (factory/config/policies/retention.yaml)")
    s.set_defaults(fn=cmd_maintenance)

    s = sub.add_parser("mcp", help="serve KBOS tools to Claude Code / Claude Desktop over MCP (stdio)")
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("store", help="Telegram storage: init | status | upload <path> | restore <id> | backup | sync | recover")
    s.add_argument("action", choices=["init", "status", "upload", "restore", "backup", "sync", "recover"])
    s.add_argument("target", nargs="?", help="upload: a file path · restore: a stored file id")
    s.add_argument("--out", help="restore/recover: where to write the file (default data/restored/; runs go back to data/runs/)")
    s.set_defaults(fn=cmd_store)

    s = sub.add_parser("google-auth", help="authorize Google Calendar/Docs (one time)")
    s.set_defaults(fn=cmd_google_auth)
    return p


def main(argv: list[str] | None = None) -> None:
    for stream_ in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(stream_, "reconfigure"):
            stream_.reconfigure(encoding="utf-8", errors="replace")
    setup_logging("WARNING")
    args = build_parser().parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
