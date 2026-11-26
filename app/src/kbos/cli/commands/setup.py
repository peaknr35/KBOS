"""`kbos` commands: install, acceptance, doctor, trust benchmark, bench, tokens, serve, up, worker, ingest, sync.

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


def cmd_install(a):
    from ..install import run_install
    run_install(interactive=not a.yes, answers_file=a.answers, interview=a.interview, step=a.step)


def cmd_acceptance(a):
    """Your own questions from the setup interview, run live and scored (M55). --save records it as proof."""
    import asyncio

    from ... import onboard as O
    svc = _svc()
    folder = svc.settings.next_yes_dir
    qs = O.load_questions(folder)
    if not qs:
        sys.exit(f"No questions yet. Add them to {folder / 'acceptance.yaml'} or run `kbos install --step questions`.")
    d = svc.settings.models.default
    model = f"{d}/{svc.settings.providers[d].model}" if d in svc.settings.providers else d
    if a.compare:                              # the same model with and without KBOS (M57)
        print(f"Running your {len(qs)} questions twice: with KBOS, then the plain model…")
        with_kbos, plain = asyncio.run(O.compare(svc, qs))
        for w, p in zip(with_kbos, plain, strict=True):
            print(f"  [{'right' if w.right else 'wrong' if w.right is False else '-'} | plain "
                  f"{'right' if p.right else 'wrong' if p.right is False else '-'}] {w.q}")
        print(O.compare_line(with_kbos, plain) + ".")
        if a.save:
            record = O.load_record(svc.settings.setup_dir / "answers.yaml")
            eid = O.save_compare(folder, with_kbos, plain, record.get("answers") or {}, model=model)
            print(f"Saved as evidence {eid} with measured claims in your proof folder (kbos pitch uses it).")
        return
    print(f"Running your {len(qs)} questions live…")
    results = asyncio.run(O.acceptance(svc, qs))
    for r in results:
        mark = "error: " + r.error[:80] if r.error else "not found" if r.abstained else f"{r.sources} source(s)"
        if r.right is not None:
            mark += ", right" if r.right else f", NOT '{r.expect}'"
        print(f"  [{mark}] {r.q}")
    s = O.score(results)
    print(O.summary_line(s) + ".")
    if a.save:
        record = O.load_record(svc.settings.setup_dir / "answers.yaml")
        d = svc.settings.models.default
        saved = O.save_acceptance(folder, results, record["answers"], model=f"{d}/{svc.settings.providers[d].model}")
        print(f"Saved as evidence {saved['id']} with a measured claim in your proof folder (kbos pitch uses it).")


def cmd_doctor(a):
    from ..doctor import run_doctor
    sys.exit(run_doctor(skip_mcp=a.quick, as_json=a.json, only=a.only))


def cmd_trustbench(a):
    """The trust benchmark (M61) on KBOS itself: the same cases other memory systems run (ops/benchmarks/)."""
    from ... import __version__
    from ...evals import trustbench as T
    if a.baseline:                            # M64: the reference row, memory with no trust rules
        r = T.run(T.KeepEverythingAdapter(), T.load(a.split))
        print(T.render(r, "baseline: keeps everything (not a product)", show_heldout=a.show_heldout))
        if a.save:
            print(f"  saved {T.save(r, 'baseline-keep-everything', {'what': 'keeps every event from anyone, returns all of it'})}")
        return
    for lvl in a.level:
        ad = T.KbosAdapter(lvl)
        try:
            r = T.run(ad, T.load(a.split))
        finally:
            ad.close()
        print(T.render(r, f"KBOS {__version__} (trust level {lvl})", show_heldout=a.show_heldout))
        if a.save:
            print(f"  saved {T.save(r, f'kbos-{lvl}', {'version': __version__, 'trust_level': lvl, 'judge': 'off', 'model': 'none'})}")
        if a.min is not None and r["by_split"]["heldout"]["total"]:
            got = r["by_split"]["heldout"]["passed"] / r["by_split"]["heldout"]["total"]
            if got < a.min:
                sys.exit(f"held-out {got:.0%} is below the floor {a.min:.0%}")


def cmd_bench(a):
    """Where a request's time goes (cli/bench.py, M39)."""
    from ..bench import previous, run_bench
    svc = _svc()
    r = run_bench(svc, model=a.model, provider=a.provider)
    p = r["python"]
    print(f"Python steps ({p['doc_kb']} KB document): clean+split {p['clean_split_ms']} ms · key terms ×1000 "
          f"{p['key_terms_1000_ms']} ms · tokens {p['tokens_doc_ms']} ms ({'tiktoken' if p['tokens_exact'] else 'estimate'}) · "
          f"json {p['json_500kb_ms']} ms")
    for q, t in r["search"].items():
        print(f"Search {q!r}: cold {t['cold_ms']} ms, warm {t['warm_ms']} ms")
    d = r["disk"]
    if d.get("random_read_avg_ms") is not None:
        print(f"Drive: {d['drive']} · {d['db_gb']} GB database · random 4 KB read {d['random_read_avg_ms']} ms (p90 {d['random_read_p90_ms']})")
    if r.get("model"):
        print(f"Model: {r['model']}")
    print("\n" + "\n".join(f"• {v}" for v in r["verdicts"]))
    if a.compare and (old := previous(svc)):
        ow = max((v["cold_ms"] for v in old["search"].values()), default=0)
        nw = max((v["cold_ms"] for v in r["search"].values()), default=0)
        print(f"\nvs {old['at']}: slowest cold search {ow:.0f} → {nw:.0f} ms")


def cmd_tokens(a):
    """Real token counts (tokens.py, M39): status, or fetch the tokenizer's encoding once."""
    from ... import tokens
    svc = _svc()
    if a.action == "fetch":
        if svc.settings.privacy.level == "local" and not a.yes:
            sys.exit("Privacy level is local, so KBOS doesn't download by itself. The encoding file comes from "
                     "openaipublic.blob.core.windows.net (about 4 MB, no data sent). Add --yes to fetch it anyway.")
        try:
            print(f"Fetched into {tokens.fetch()}")
        except Exception as exc:  # noqa: BLE001 - network or install problems, said plainly
            sys.exit(f"Couldn't fetch the encoding: {exc}")
    st = tokens.status()
    installed = "installed" if st["installed"] else 'not installed (pip install "kbos[tokens]")'
    cached = "cached" if st["fetched"] else "not fetched"
    counts = f"exact ({st['encoding']})" if st["exact"] else "the ÷4 estimate"
    print(f"tiktoken {installed} · encoding {cached} · counts are {counts}")


def cmd_serve(a):
    import os

    import uvicorn
    from ...config import get_settings
    s = get_settings()
    host = a.host or s.server.host
    if host != s.server.host:
        # The no-token refusal (api/auth.startup_check) reads [server] host: it must see the address uvicorn really
        # binds, or `--host 0.0.0.0` would open your data to the network with no token and no warning.
        os.environ["KBOS_SERVER__HOST"] = host
        get_settings.cache_clear()
    # uvicorn's own access log is off: kbos.access logs every request with share tokens masked (api/app.log_path)
    uvicorn.run("kbos.api.app:create_app", factory=True, host=host, port=a.port or s.server.port, reload=a.reload,
                access_log=False)


def cmd_up(a):
    from ..up import run_up
    run_up(restart=a.restart, open_browser=not a.no_browser, port=a.port)


def cmd_worker(a):
    from ...runtime.worker import run_worker
    run_worker(_svc(), once=a.once)


def cmd_ingest(a):
    svc = _svc()
    target = a.path
    if target == "obsidian":
        target = svc.settings.knowledge.obsidian_vault
        if not target:
            sys.exit("Set [knowledge] obsidian_vault in factory/config/settings.toml first.")
    if target == "notion":
        from ...integrations.notion import ingest_notion
        stats = asyncio.run(ingest_notion(svc))
    else:
        from ...jobs import Job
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
    from ...storage import activity
    svc = _svc()
    k = svc.settings.knowledge
    if not k.sync:
        sys.exit("No folders to sync. Add [[knowledge.sync]] entries (path = \"...\") to factory/config/settings.toml.")
    from ...jobs import Job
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
                                              progress=lambda i, total, f, where=where: job.progress(i, current=f"{where} · {f}", total=total))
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
            from ...connectors.sync import sync_all
            for r in asyncio.run(sync_all(svc)):
                line = f"connector {r['connector']}: " + (r.get("got") or f"{r.get('resources', 0)} resources · {r.get('tools', 0)} tool results") + (
                    f" · {'; '.join(r['errors'])[:200]}" if r.get("errors") else "")
                print(line, flush=True)
                job.log(line)
            from ...computer import scan
            scan(svc)
        except Exception as exc:  # noqa: BLE001 - folders are the main job; a connector problem is reported, not fatal
            job.log(f"connectors/computer: {exc}")
    if svc.embedder.available:   # semantic memory on: embed the new/changed passages (after the Sync job released its lock)
        from ...providers.embeddings import embed_pending
        totals["embedded"] = embed_pending(svc).get("embedded", 0)
    activity(svc.db.conn, "ingest", f"Sync: {totals['added']} new, {totals['updated']} updated across {len(k.sync)} folders", totals)
    print(f"Done: {totals}")
