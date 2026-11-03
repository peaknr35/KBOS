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
    run_install(interactive=not a.yes, answers_file=a.answers, interview=a.interview, step=a.step)


def cmd_acceptance(a):
    """Your own questions from the setup interview, run live and scored (M55). --save records it as proof."""
    import asyncio

    from .. import onboard as O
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
    from .doctor import run_doctor
    sys.exit(run_doctor(skip_mcp=a.quick))


def cmd_trustbench(a):
    """The trust benchmark (M61) on KBOS itself: the same cases other memory systems run (ops/benchmarks/)."""
    from .. import __version__
    from ..evals import trustbench as T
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
    from .bench import previous, run_bench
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
    from .. import tokens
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
            from ..connectors.sync import sync_all
            for r in asyncio.run(sync_all(svc)):
                line = f"connector {r['connector']}: " + (r.get("got") or f"{r.get('resources', 0)} resources · {r.get('tools', 0)} tool results") + (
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
        failed = None
        async for ev in answer_stream(svc, a.question, provider=a.provider, use_web=not a.no_web, notes="always"):
            if ev["type"] == "delta":
                print(ev["text"], end="", flush=True)
            elif ev["type"] == "error":             # never a blank screen: say what went wrong and how to fix it
                failed = ev["message"]
            elif ev["type"] == "status":
                print(f"  · {ev['message']}", file=sys.stderr)
            elif ev["type"] == "done":
                print()
                for c in ev.get("citations", []):
                    print(f"  [{c['id']}] {c['title']} — {c['location']}", file=sys.stderr)
                if ev.get("memory_abstained"):
                    print("  · memory: nothing reliable for this", file=sys.stderr)
                if a.why:                           # how this answer was made: used, and left out with why (M60)
                    from ..knowledge.provenance import render
                    print(render(ev.get("provenance") or {}), file=sys.stderr)
                if ev.get("answer_id"):
                    print(f"  · was this right?  kbos feedback {ev['answer_id']} good   |   "
                          f"kbos feedback {ev['answer_id']} bad \"what's actually true\"", file=sys.stderr)
        return failed
    failed = asyncio.run(go())
    if failed:
        import re
        missing = re.search(r"model '([^']+)' not found", failed)
        fix = (f"ollama pull {missing[1]}" if missing and "ollama" in failed else
               "add a key to .env, start Ollama (ollama serve), or try --provider stub")
        sys.exit(f"Couldn't answer: {failed}\n  Fix: {fix}.  `kbos doctor` checks your setup.")


def cmd_feedback(a):
    from ..memory.episodic.feedback import FeedbackError, give
    try:
        r = give(_svc(), a.answer_id, a.verdict, " ".join(a.correction) or None)
    except FeedbackError as exc:
        sys.exit(str(exc))
    ep = r["episode"]
    print(f"recorded {ep['id']} ({ep['outcome']}) · memories {'helped' if ep['outcome'] == 'good' else 'marked'}: "
          f"{r['learned']['memories']} · links changed: {r['learned']['links']}")
    if r["attribution"]:
        print(f"what went wrong: {r['attribution']} — {r['fix']}")
    for lid in r["lessons_proposed"]:
        print(f"proposed a lesson for your review: {lid}  (kbos lesson review)")
    for d in r["memory"]:
        print(f"remembered from your correction: {d.get('action')} {d.get('memory_id') or ''}")


def _lab_small(svc, a):
    """Small models for narrow jobs (M52): measure on your own labelled decisions, switch only with proof."""
    from ..config import save_section
    from ..lab import judgments as J
    from ..lab import small
    from ..paths import settings_file
    ref = a.model or svc.settings.models.cheap or "ollama/qwen2.5:3b"
    if a.action == "demote":
        save_section(settings_file(), "small_models", {"intent": ""})
        print("Intent is decided by the rules again (restart KBOS).")
        return
    if a.action == "tasks":
        for task, c in J.counts(svc.db.conn).items():
            print(f"  {task:<12} {c['decisions']:>6} decisions logged · {c['labelled']:>5} with an outcome from what you did")
        for task in small.LABELS:
            r = asyncio.run(small.evaluate(svc, task, ref))
            print(f"  {task:<12} {ref}: {r['why']}")
        cur = svc.settings.small_models.intent
        print(f"Intent now: {'the small model ' + cur if cur else 'the rules'}. Switch with proof: kbos lab promote intent [--model provider/model]")
        return
    task = a.task or "intent"
    if task != "intent":
        sys.exit("only intent can be switched for now (the memory gate is measured, its labels come in slower)")
    r = asyncio.run(small.evaluate(svc, task, ref))
    print(r["why"])
    if not r.get("wins"):
        sys.exit("Not switched: the small model has to beat the rules on your own decisions first.")
    save_section(settings_file(), "small_models", {"intent": ref}, "set by `kbos lab promote` after it beat the rules")
    print(f"Intent now decided by {ref}. Restart KBOS (kbos up --restart); kbos lab demote goes back to the rules.")


def cmd_lab(a):
    """The adapter lab (M30): every step is a command you give; nothing trains or ships on its own."""
    from pathlib import Path

    from .. import lab
    from ..lab import dataset, release, train
    svc = _svc()
    if a.action in ("tasks", "promote", "demote"):
        return _lab_small(svc, a)
    try:
        if a.action == "status":
            st = lab.status(svc)
            for c in st["checks"]:
                print(f"  {'✓' if c['ok'] else '✗'} {c['check']}: {c['detail']}")
            print("eligible to train" if st["eligible"] else "not eligible: memory and lessons first (docs/concepts/learning.md)")
        elif a.action == "dataset":
            m = dataset.build(svc)
            print(f"dataset {m['hash'][:16]}: {m['counts']} · behaviours {m['behaviours']}  ({m['path']})")
        elif a.action == "approve":
            ds = dataset.latest(svc.settings)
            if not ds:
                sys.exit("no dataset yet: kbos lab dataset")
            print(f"approved training on dataset {lab.approve(svc.settings, ds['hash'])['dataset'][:16]}")
        elif a.action == "prepare":
            p = train.prepare(svc)
            print(f"wrote {p['dir']}\\config.json + train.py\nrun it in your training environment:\n  {p['command']}"
                  + ("" if p["eligible"] else "\n(not eligible yet: `kbos lab train` will refuse; see `kbos lab status`)"))
        elif a.action == "train":
            r = train.run(svc)
            print(f"adapter ready: {r['adapter']}\nnext: kbos lab compare --candidate <ollama model> (create it from the adapter first)")
        elif a.action == "compare":
            if not a.candidate:
                sys.exit("kbos lab compare --candidate ollama/<model made from the adapter>")
            from ..evals.runner import run_evals
            ds = dataset.latest(svc.settings)
            base = f"ollama/{svc.settings.lab.ollama_base}"
            rb = asyncio.run(run_evals(svc, label="lab-base", provider=base))
            rc = asyncio.run(run_evals(svc, label="lab-candidate", provider=a.candidate))
            hb = asyncio.run(release.heldout_score(svc, base, str(Path(ds["path"]) / "heldout.jsonl")))
            hc = asyncio.run(release.heldout_score(svc, a.candidate, str(Path(ds["path"]) / "heldout.jsonl")))
            cmp = release.compare(rb, rc, hb, hc)
            (Path(svc.settings.data_dir) / "lab" / "last-compare.json").write_text(json.dumps(cmp, indent=2), encoding="utf-8")
            print(f"held-out: base {hb:.0%} · candidate {hc:.0%} · {'SHIPS' if cmp['ships'] else 'does not ship'}: {cmp['why']}")
        elif a.action == "release":
            f = Path(svc.settings.data_dir) / "lab" / "last-compare.json"
            if not f.exists() or not a.adapter:
                sys.exit("run `kbos lab compare` first, then: kbos lab release --adapter <adapter-gguf folder>")
            ds = dataset.latest(svc.settings)
            m = release.release(svc.settings, a.adapter, ds["hash"] if ds else "", json.loads(f.read_text(encoding="utf-8")))
            print(f"released {m['model']} (v{m['version']}). To use it, set in settings.toml:  [models] default = \"{m['model']}\"")
        elif a.action == "rollback":
            prev = release.rollback(svc.settings)
            print(f"current release is now {prev['model']}" if prev else
                  "no adapter is current now: set [models] default back to your base model")
    except (lab_errors()) as exc:
        sys.exit(str(exc))


def lab_errors():
    from ..lab.release import ReleaseError
    from ..lab.train import LabError
    return (LabError, ReleaseError)


def cmd_episodes(a):
    from ..memory.episodic import episodes
    svc = _svc()
    if a.stats:
        print(json.dumps(episodes.stats(svc.db.conn), indent=2))
        return
    for e in episodes.listing(svc.db.conn, a.kind, a.outcome, a.limit):
        line = f"{e['created_at'][:16]}  {e['kind']:<7} {e['outcome']:<7} {e['task'][:70]}"
        if e.get("attribution"):
            line += f"  [{e['attribution']}]"
        print(line)
        if e.get("feedback"):
            print(f"    you said: {e['feedback'][:120]}")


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


def _changed_files(root: str) -> list[str]:
    """Files changed since the last commit (plus new, untracked ones), relative to the graph's folder."""
    import subprocess
    out = []
    for cmd in (["diff", "--name-only", "--relative", "HEAD"], ["ls-files", "--others", "--exclude-standard"]):
        r = subprocess.run(["git", "-c", "safe.directory=*", "-C", root, *cmd], capture_output=True, text=True)
        out += [x.strip() for x in r.stdout.splitlines() if x.strip()]
    return list(dict.fromkeys(out))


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
        if a.action == "impact":
            from pathlib import Path
            files = [str(Path(t).resolve()) if Path(t).exists() else t for t in a.terms] or _changed_files(g.root)
            if not files:
                print(f"No changes in {g.root} (git diff is empty). Name files: kbos graph impact <file> ...")
                return
            r = q.impact(g, files, depth=a.depth)
            text = q.impact_text(r)
        elif a.action == "symbol":
            r = q.symbols(g, " ".join(a.terms))
            text = "\n".join(f"{h['kind']:<9} {h['name']}  {h['file']}:{h['line']}  used by {h['used_by']}" for h in r) or "no match"
        elif a.action == "explain":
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


def _backup_vault(svc, titles: bool = False):
    """Before the first layout (index.md still the old full catalog) or any retitling: copy index.md, log.md and the
    pages that will change to data/backups/vault-<time>/. Returns the folder, or None when there was nothing to keep."""
    import shutil
    import time
    from pathlib import Path

    from ..wiki.layout import bad_titles
    w = svc.wiki
    first = (w.root / "index.md").exists() and not (w.root / "AGENTS.md").exists()
    pages = [p["path"] for p in bad_titles(w.pages())] if titles else []
    if not first and not pages:
        return None
    dest = svc.settings.data_dir / "backups" / f"vault-{time.strftime('%Y%m%d-%H%M%S')}"
    for rel in ([w.root / "index.md", w.root / "log.md"] if first else []) + [Path(p) for p in pages]:
        if Path(rel).exists():
            target = dest / Path(rel).relative_to(w.root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rel, target)
    return dest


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
    elif a.action in ("layout", "fix-titles"):
        backup = None if a.dry_run else _backup_vault(svc, titles=a.action == "fix-titles")
        if a.action == "fix-titles":
            changes = w.fix_titles(dry_run=a.dry_run)
            for c in changes[:20]:
                print(f"  {' '.join(c['old'].split())[:70]}  →  {c['new']}")
            print(f"{len(changes)} page(s) {'would be' if a.dry_run else ''} retitled"
                  + ("" if a.dry_run or not changes else f" (originals in {backup})"))
            if a.dry_run or not changes:
                return
        r = w.layout()
        print(f"Vault layout: {r['pages']} pages · index.md {r['hub_bytes'] / 1024:.1f} KB · largest shard "
              f"{r['largest_shard_bytes'] / 1024:.1f} KB · log {r['log']['entries']} entries in {r['log']['months']} "
              f"month file(s) · {r['bad_titles']} bad title(s) left" + (f"\nBacked up first: {backup}" if backup else ""))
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
    from ..memory.semantic import claims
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


def cmd_context(a):
    from ..session_brief import main as brief          # light on purpose: it runs on every AI session start
    brief((["--for-hook"] if a.for_hook else []) + (["--cwd", a.cwd] if a.cwd else []) + ["--max-tokens", str(a.max_tokens)])


def cmd_observer(a):
    """The session observer (M67): status · label <id> yes|no · speak · quiet. It starts log-only."""
    from ..config import load_settings
    from .. import observer as O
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
    from ..memory.semantic import standing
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


def cmd_decide(a):
    from ..memory.semantic.decisions import render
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
    from ..memory.semantic import claims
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
    from ..memory.semantic.importers import run_import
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
    g = est["guard"]
    if g["too_big"] and not a.limit:
        sys.exit(f"Too big for this machine: {g['vectors']:,} vectors ≈ {g['matrix_gb']} GB in memory, more than a quarter of "
                 f"{g['ram_gb']} GB RAM. Semantic search keeps every vector in one matrix; at this size it needs an ANN index "
                 "(see docs/operations/production-readiness.md). Embed part of the library with --limit, or --include-code off.")
    if a.dry_run:
        return
    print(json.dumps(embed_pending(svc, include_code=a.include_code, limit=a.limit), indent=2))


def cmd_sleep(a):
    from ..memory.loop.consolidate import consolidate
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
    from .. import troubleshoot as T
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
        from ..knowledge import approved
        conn = svc.db.conn
        checks = "; ".join(f"{pb.questions[q]['text']} {pb.questions[q]['answers'][k].get('label', k)}" for q, k in readings.items())
        fixes = "\n".join(f"- {f.get('action')} (check: {f.get('check', '')})" for f in v["fixes"])
        item = approved.approve(conn, approved.propose(
            conn, f"{pb.title}: {checks}", f"Cause: {pb.causes[v['cause']]['label']}.\nFixes to try:\n{fixes}")["id"])
        print(f"saved as approved answer {item['id']}")


def cmd_timer(a):
    """Time saved, measured (M57): the usual way vs with KBOS."""
    from ..proof import timing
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
            print(f"{timing.mark_recurred(conn, a.target, True)['id']}: marked as came back")
        else:
            r = timing.report(conn)
            print(timing.summary_line(r))
            if a.save:
                from .. import onboard as O
                rec = O.load_record(svc.settings.setup_dir / "answers.yaml")
                eid = timing.save(conn, svc.settings.next_yes_dir, rec.get("answers") or {})
                print(f"saved as {eid} in {svc.settings.next_yes_dir}: kbos pitch can use it")
    except (KeyError, ValueError) as exc:
        sys.exit(str(exc))


def cmd_answers(a):
    """Approved answers (M57): the answers you signed off as official."""
    from ..knowledge import approved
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
        from ..memory.metamemory.health import render, report
        print(render(report(m.db.conn, m.settings.memory.confirm_after_days)))
        return
    if a.action == "export":                  # memory you own (M60): JSON or Markdown, with sources and history
        from ..memory.export import write
        out = write(m.db.conn, a.out or ("kbos-memory.json" if a.format == "json" else "kbos-memory"), a.format)
        print(f"exported {out['memories']} memories ({out['sources']} sources, {out['events']} history lines) to {out['path']}")
        print("bring it back anywhere with: kbos import-memory " + out["path"])
        return
    if a.action == "confirm" and not a.id:    # still true? (M60): the facts nobody confirmed in a long time
        from ..memory.metamemory.confirm import due
        days = m.settings.memory.confirm_after_days
        items = due(m.db.conn, days)
        for x in items:
            print(f"{x['id']}  [{x['kind']}] {x['content']}  (last confirmed {x['last_confirmed'][:10]})")
        print(f"{len(items)} not confirmed in {days} days. Still true: kbos memory confirm <id> · changed: kbos correct <id> \"…\""
              if items else ("(nothing to re-confirm)" if days else "re-confirming is off ([memory] confirm_after_days = 0)"))
        return
    if a.action == "ladder":                  # the trust ladder (M57): where you are, and what your record earns
        from ..memory.metamemory import ladder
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
        print(f"{len(queue)} waiting. kbos memory approve <id> · edit <id> \"your wording\" · reject <id> · resolve <keep-id> <drop-id>"
              if queue
              else "(nothing waiting)")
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
        try:
            m.approve(a.id)
        except ValueError as exc:             # quarantined (M68): it can only be rejected
            sys.exit(str(exc))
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
        m.resolve_conflict(a.id, a.other)
        print(f"kept {a.id}; {a.other} is now history")


def cmd_forget(a):
    _svc().memory.forget(a.memory_id, purge=a.purge)
    print("forgotten" + (" and purged" if a.purge else ""))


def cmd_correct(a):
    d = _svc().memory.correct(a.memory_id, a.text)
    print(f"{d.action}: {d.memory_id} (supersedes {a.memory_id})")


def cmd_index_dates(a):
    """Dates written in your documents (M56): new imports get them; this reads the older ones once."""
    svc = _svc()
    n = svc.knowledge.index_dates(progress=lambda done: print(f"  {done:,} passages read", end="\r"))
    print(f"\nread {n:,} passages; a question about a time (\"in March\", \"last year\") now finds the passages dated then")


def cmd_today(a):
    from ..memory.reports.briefing import render_briefing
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


def cmd_spec(a):
    from ..runtime import spec as S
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
    from ..config import secret
    if a.action in ("encrypt-db", "decrypt-db"):          # encryption at rest (M62): before opening the database
        from ..config import load_settings
        from ..storage import encrypt as E
        from ..storage.db import DB_KEY_ENV, DatabaseLocked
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
    from ..security import audit as A
    svc = _svc()
    if a.action == "probe":
        from ..security.probe import ProbeError, probe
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
    from ..runtime import debt as D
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

    from ..runtime.designcheck import check_tree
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
    persona = a.persona
    if a.specialist:
        from ..runtime.specialists import get
        if not get(svc.settings, a.specialist):
            sys.exit(f"no specialist '{a.specialist}' (kbos agents list)")
        persona = "@" + a.specialist.lstrip("@")
    run = create_run(svc, goal=a.goal or spec.splitlines()[0].lstrip("# ").strip(), spec=spec,
                     persona=persona, provider=a.provider, approved=True, budget_tokens=a.budget, model=a.model)
    print(f"queued {run['id']}  ->  kbos monitor {run['id']}   (needs a running `kbos worker`)")


def cmd_agents(a):
    from ..config import load_settings
    from ..runtime import specialists as sp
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
        sp.set_star(s, a.target or "", a.action == "star")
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
    from ..runtime import council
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
    from ..runtime.monitor import monitor
    monitor(_svc(), a.run_id, follow=not a.no_follow)


def cmd_runs(a):
    from ..runtime.scheduler import list_runs
    if a.archive:
        print(f"archived to {_archive_run(_svc(), a.archive)}")
        return
    for r in list_runs(_svc(), limit=a.limit):
        print(f"{r['id']}  {r['status']:<15} {r['stage']:<13} {r['goal'][:70]}")


def _archive_run(svc, run_id: str):
    """A run's delivered files as one dated zip in data/runs/archive/ (the files stay where they are)."""
    import zipfile
    from pathlib import Path

    from ..runtime.scheduler import get_run
    from ..runtime.teams import team_of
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
    from ..config import load_settings
    from ..runtime import teams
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
    from ..config import load_settings
    from .update import run_update
    sys.exit(run_update(a, load_settings()))


def cmd_answer(a):
    from ..runtime.scheduler import answer_task
    answer_task(_svc(), a.run_id, a.answer, task_id=a.task)
    print("answered")


def cmd_revise(a):
    from ..runtime.scheduler import revise_run
    run = revise_run(_svc(), a.run_id, a.feedback, keep=a.keep)
    print(f"revising {a.run_id} ({run['status']})  ->  kbos monitor {a.run_id}   (needs a running `kbos worker`)"
          + ("\nkept as a lesson: the next runs it applies to start from it (kbos lesson list)" if a.keep else ""))


def cmd_loop(a):
    from ..runtime import loop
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
    from ..memory.procedural import lessons as L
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
    import json
    from pathlib import Path

    from ..contextlab import LabError, corpus, report, runner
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

    from ..vocab import VocabError, store, tagger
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
            from ..vocab.graph import build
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
    from ..memory.semantic import unknowns as U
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

    from ..memory.procedural import skills as S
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
    from ..memory.episodic.work import rubric_health
    from ..memory.semantic import owner_model as OM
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
    from ..memory.episodic import work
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
    from ..runtime.blueprint import BlueprintError, import_run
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
    from ..memory.procedural import lessons as L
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


def cmd_remote(a):
    from ..config import load_settings
    from ..paths import settings_file
    from .remote import run_remote
    sys.exit(run_remote(a.action, load_settings(), settings_file()))


def cmd_notify(a):
    from .. import notify
    svc = _svc()
    if not notify.enabled(svc.settings):
        sys.exit("Alerts are off: they need TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID (or [notify] chat) in .env, "
                 "and [notify] telegram not set to off.")
    if a.action == "test":
        notify.test_message(svc)
        print("Sent a test message to your Telegram chat.")
    else:
        r = notify.pass_once(svc, notify.client(svc.settings))
        print(f"sent {r['sent']} alert(s), marked {r['settled']} handled")


def cmd_nudges(a):
    """What KBOS said on its own (M47): list, run one pass, or answer one."""
    from .. import proactive as P
    svc = _svc()
    if a.action == "run":
        tg = None
        from .. import notify
        if notify.enabled(svc.settings):
            tg = notify.client(svc.settings)
        r = P.pass_once(svc, tg=tg)
        print("off: [proactive] on = false" if r.get("off") else
              f"found {r['offered']} new · said {r['said']} · held {r['held']} for the digest" + (" · sent a digest" if r["digest"] else ""))
    elif a.action in P.VERBS:
        if not a.id:
            sys.exit(f"kbos nudges {a.action} <id>")
        try:
            n = P.act(svc, int(a.id), a.action, a.index)
        except (P.NudgeError, ValueError) as exc:
            sys.exit(str(exc))
        print(f"{a.action}: {n['title']}" + (f"\n\n{n['body']}" if a.action == "do" and n.get("body") else ""))
        return
    shown = P.listing(svc.db.conn, ("shown", "later", "held") if a.all else ("shown", "later"))
    if not shown:
        print("Nothing to say right now.")
    for n in shown:
        flag = "!" if n["urgent"] else ("·" if n["status"] != "held" else "…")
        acts = " | ".join(f"{x.get('label')}" for x in n["actions"] if not x.get("done"))
        print(f"{flag} [{n['id']}] {n['title']}" + (f"  ({n['status']})" if n["status"] != "shown" else "")
              + (f"\n    {acts}  →  kbos nudges do {n['id']}" if acts else ""))


def cmd_listen(a):
    """A wake word on this PC (M48): hears only the phrase, then one turn goes to KBOS."""
    from ..config import secret
    from ..voice.listen import run
    svc = _svc()
    url = a.url or f"http://127.0.0.1:{svc.settings.server.port}"
    try:
        run(url, secret("KBOS_API_TOKEN"), a.phrase or svc.settings.voice.wake_phrase, a.threshold)
    except KeyboardInterrupt:
        print("Stopped listening.")


def cmd_voice(a):
    """Voice (M48): what's installed and in flight, or measure an engine on your recordings."""
    from ..voice import ledger as L
    from ..voice.speech import available
    svc = _svc()
    if a.action == "compare":
        from ..voice.compare import compare
        if not a.folder:
            sys.exit("kbos voice compare <folder>   (audio files + a same-name .txt with what you said, optional .op)")
        from ..voice.compare import compare_all
        from ..voice.live import LiveRefused
        from ..voice.speech import SpeechUnavailable
        try:
            reports = compare_all(svc, a.folder) if a.engine == "all" else [compare(svc, a.folder, a.engine)]
        except (ValueError, OSError, LiveRefused, SpeechUnavailable) as exc:
            sys.exit(str(exc))
        for r in reports:
            if r.get("refused"):
                print(f"{r['engine']}: not measured, {r['refused']}")
                continue
            for x in r["rows"]:
                print(f"  {x['file']:<28} wer {x['wer'] if x['wer'] is not None else '-':<6} {x['ms']:>6} ms  op {x['op']}"
                      + ("" if x["op_ok"] is None else (" ✓" if x["op_ok"] else " ✗")) + f"  · {x['heard'][:70]}")
            print(f"{r['engine']}: word error rate {r['wer']}, {r['ms']} ms per recording, operations right {r['op_accuracy']}")
        return
    sp = available()
    print(f"voice {'on' if svc.settings.voice.on else 'off'} · engine {svc.settings.voice.engine} · "
          f"hearing {'yes' if sp['stt'] else 'no'} · speaking {'yes' if sp['tts'] else 'no (the dashboard uses the browser voice)'}")
    if sp["install"]:
        print(f"  to add local speech: {sp['install']}")
    if svc.settings.voice.engine == "gemini_live":
        from ..voice.live import refuse
        why = refuse(svc)
        print(f"  cloud voice: {'ready (' + svc.settings.voice.live_model + ')' if not why else 'off, ' + why}")
    for t in L.live(svc.db.conn):
        print(f"  … [{t['id']} v{t['version']}] {t['objective'].splitlines()[0][:90]}")
    for t in L.deliverable(svc.db.conn):
        print(f"  ✓ ready: {t['objective'].splitlines()[0][:90]}")


def cmd_failures(a):
    """The mistake log (M54): list, add one by hand, promote repeats to rules, or link rows to a rule you wrote."""
    from ..memory.procedural import failures as F
    svc = _svc()
    conn = svc.db.conn
    if a.action == "add":
        if not (a.task and (a.did or a.should)):
            sys.exit('kbos failures add --task "..." --did "..." --should "..." [--severity 1-5] [--category ...] [--fix ...]')
        try:
            r = F.record(conn, a.task, a.did, a.should, agent=a.agent, category=a.category, severity=a.severity,
                         caught_by=a.caught_by, fix=a.fix, client=a.client)
        except F.FailureError as exc:
            sys.exit(str(exc))
        if r is None:
            sys.exit("the mistake log needs the latest database: restart KBOS once (migration 0031)")
        print(f"logged (seen {r['seen']}x)" + ("  → a repeat: it becomes a proposed rule at the next sleep, or now with "
                                               "`kbos failures weekly`" if r["seen"] >= F.REPEAT else ""))
    elif a.action == "weekly":
        made = F.promote(svc)
        if not made:
            print("No repeats or severe one-offs. Nothing to promote.")
        for m in made:
            print(f"{m['rule_id']}: seen {m['seen']}x, severity {m['severity']} → proposed lesson {m['lesson_id']} · draft eval {m['case']}")
    elif a.action == "resolve":
        if not (a.key and a.rule):
            sys.exit("kbos failures resolve --key <key> --rule R-NNN")
        print(f"linked {F.resolve(conn, a.key, a.rule)} row(s) to {a.rule}")
    else:
        found = F.listing(conn, open_only=a.open)
        if not found:
            print("No mistakes logged" + (" that aren't a rule yet." if a.open else " yet."))
        for f in found:
            print(f"[{f['id']}] sev {f['severity']} · {f['category']} · {f['agent'] or '-'} · {f['created_at'][:10]}"
                  + (f" · {f['rule_id']}" if f["rule_id"] else "") + f"\n    task: {f['task'][:90]}\n    did: {f['did'][:90]}"
                  + (f"\n    should: {f['should'][:90]}" if f["should"] else ""))


def cmd_review(a):
    """An AI review of your diff that fails closed (M54). Exit 1 when it blocks: the pre-push hook relies on that."""
    from ..review import core
    from ..review import run as R
    if a.install_hook:
        f = R.install_hook(sys.argv[0] if sys.argv[0].lower().endswith((".exe", "kbos")) else "kbos")
        print(f"installed {f}: every push is reviewed first (skip once with git push --no-verify)")
        return
    if a.sign_off:
        files = core.sensitive(core.changed(R.spec_for(push=True)))
        print("Sensitive files in this push:\n  " + ("\n  ".join(files) or "(none)"))
        for line in core.CHECKLIST:
            if input(f"  {line}? [y/N] ").strip().lower() not in ("y", "yes"):
                sys.exit("Not signed off.")
        R.sign(R.head())
        print(f"Signed off {R.head()[:10]}.")
        return
    svc = _svc()
    r = R.review(svc, staged=a.staged, rng=a.range, push=a.push)
    print(r["report"])
    if r["sensitive"]:
        print("\nSensitive files: " + ", ".join(r["sensitive"]) + ("" if r.get("signed") else "  (needs `kbos review --sign-off` before a push)"))
    if r["blocks"]:
        sys.exit(1)


def cmd_pitch(a):
    """A pitch for one person from your proof folder, data/next-yes/ (M55)."""
    import asyncio

    from .. import pitch as P
    from ..config import load_settings
    folder = load_settings().next_yes_dir
    if P.seed(folder):
        print(f"Created {folder} from the template. Fill me.md and one work/ file first (factory/playbooks/next-yes.md).")
    r = P.check(folder, a.may_name)
    if a.check or not a.who:
        print(f"{len(r['claims'])} claim(s), {len(r['usable'])} usable in a pitch "
              f"({'PUBLIC, NO NAMES, ASK FIRST' if a.may_name else 'PUBLIC and NO NAMES'}; PRIVATE never):")
        for c in r["usable"]:
            print(f"  [{c.how}] {c.text}" + (f": {c.number}" if c.number else ""))
        print("Gaps:\n  " + ("\n  ".join(r["gaps"]) or "none found"))
        return
    try:
        out = asyncio.run(P.build(_svc(), folder, a.who, a.kind, a.ask, a.opportunity, a.may_name, a.provider))
    except Exception as exc:  # noqa: BLE001 - a missing model or file, said plainly
        sys.exit(f"Couldn't write the pitch: {exc}\n`kbos doctor` checks your model setup.")
    print(f"Saved {out['path']} ({len(out['used'])} claim(s) used). Read it before you send it.")
    if out["unbacked"]:
        print("Check these numbers, they aren't in your folder: " + ", ".join(out["unbacked"]))
    if out["overclaims"]:
        print("Check these words, your folder can't back them up: " + ", ".join(out["overclaims"]))
    if out["gaps"]:
        print("Gaps:\n  " + "\n  ".join(out["gaps"]))


def cmd_log(a):
    from ..memory.reports.daily_log import write_daily_log
    r = write_daily_log(_svc(), a.day if a.day and a.day != "today" else None)
    print(f"wrote {r['path']}: {r['finished']} finished, {r['waiting']} waiting on you, ${r['cost_usd']:.2f}")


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
            print(f"{a.name}: " + (info.get("detail") or f"{len(info['tools'])} tools, {len(info['resources'])} resources"))
        elif a.action == "tools":
            info = C.cached(s, a.name) or asyncio.run(C.test(s, a.name))
            for t in C.offered(C.get(s, a.name), info):
                kind = ("read-only" if t["server_read_only"] else "read-only (you)") if t["read_only"] else "asks you"
                print(f"  {C.tool_name(a.name, t['name']):<40} {kind:<15}  {t['description'][:80]}")
            for r in info["resources"]:
                print(f"  resource {r['uri']}  {r['name']}")
        elif a.action == "sync":
            from ..connectors.sync import sync
            r = asyncio.run(sync(svc, a.name))
            got = r.get("got") or (f"{r['notebooks']} notebooks · {r['sources']} sources" + (f" ({r['skipped']} over the cap)" if r["skipped"] else "")
                                   if "notebooks" in r else f"{r['resources']} resources · {r['tools']} tool results")
            print(f"{a.name}: {got} · {r['updated']} changed" + (f" · errors: {'; '.join(r['errors'])}" if r["errors"] else ""))
        elif a.action == "notebooklm":
            from ..connectors import notebooklm
            r = asyncio.run(notebooklm.connect(s, a.command))
            print(f"! {r['warning']}")
            if r["error"]:
                sys.exit(f"added notebooklm, but it didn't answer: {r['error']}")
            print(f"notebooklm: {r['tools']} tools ready" + (f" (missing: {', '.join(r['missing'])})" if r["missing"] else "")
                  + ".  Next: kbos connect sync notebooklm  ·  kbos notebook list")
        elif a.action == "gmail":
            from ..connectors import gmail
            cfg = gmail.connect(s, a.account or "personal")
            info = asyncio.run(C.test(s, gmail.NAME))
            print(f"gmail: {info['detail']} (read-only).  Next: kbos connect sync gmail  (first run reads "
                  f"{gmail.opts(cfg)['first_run_days']} days, up to {gmail.opts(cfg)['max_threads']} threads a run)")
        elif a.action == "claude-code" and (a.hook or a.remove):     # M66: the session-start hook
            from ..connectors import claude_code
            target = claude_code.CLAUDE_HOME / "settings.json"
            if a.remove:
                print(f"removed the KBOS hooks from {target}" if claude_code.remove_hook(target) else "no KBOS hook was installed")
                return
            print(f"This adds a SessionStart hook and a UserPromptSubmit hook (the observer, log-only until it earns "
                  f"speaking) to {target} (the rest of the file is kept):\n" + json.dumps(claude_code.hook_entry(), indent=2))
            if not a.yes and input("Write it? [y/N] ").strip().lower() not in ("y", "yes"):
                print("nothing written")
                return
            claude_code.install_hook(target)
            print("installed: new Claude Code sessions start with your KBOS brief (try: kbos context); the observer logs what it would "
                  "offer (kbos observer status). Undo: kbos connect claude-code --remove")
        elif a.action == "claude-code":
            from ..connectors import claude_code
            claude_code.connect(s, a.name or "")
            info = asyncio.run(C.test(s, claude_code.NAME))
            fine, what, fix = claude_code.retention()
            print(f"claude-code: {info['detail']}.  Next: kbos connect sync claude-code" + ("" if fine else f"\n! {what}: {fix}"))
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


def cmd_notebook(a):
    from ..connectors import notebooklm
    from ..connectors.client import ConnectorError
    svc = _svc()
    try:
        if a.action == "list":
            for nb in asyncio.run(notebooklm.notebooks(svc.settings)):
                print(f"{nb.get('id', '')}  {nb.get('source_count', 0):>3} sources  {nb.get('title', '')}")
        elif a.action == "ask":
            if len(a.words) < 2:
                sys.exit('kbos notebook ask "<notebook>" <question>')
            r = asyncio.run(notebooklm.ask(svc.settings, a.words[0], " ".join(a.words[1:])))
            print(f"[{r['notebook']}]\n{r['answer']}")
        else:
            if len(a.words) != 2:
                sys.exit(f'kbos notebook studio "<notebook>" <{"|".join(notebooklm.STUDIO_TYPES)}>')
            print(f"making a {a.words[1]} in NotebookLM (this can take several minutes)…", flush=True)
            r = asyncio.run(notebooklm.studio(svc, a.words[0], a.words[1], a.prompt))
            print(f"saved {r['file']}" + (f"\nvault page: {r['page']}" if r["page"] else ""))
    except KeyError:
        sys.exit("NotebookLM isn't connected yet: kbos connect notebooklm")
    except ConnectorError as exc:
        sys.exit(str(exc))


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
    from ..storage.atomic import atomic_write_text
    atomic_write_text(f, text)


def _minutes(text: str) -> int:
    """"30m", "2h", "1d" or plain minutes."""
    t = (text or "60").strip().lower()
    mult = {"m": 1, "h": 60, "d": 1440}.get(t[-1:], None)
    return int(float(t[:-1]) * mult) if mult else int(t)


def cmd_grant(a):
    """Access that ends (M65): more access for one written job, ending by itself."""
    from ..runtime import grants as G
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

    from .. import privacy_erase as E
    from ..privacy import statement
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
    from ..config import load_settings
    from ..security import launch as L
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
    from ..phone import LEVELS, status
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
    from ..runtime import rubrics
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
    from ..board import STATUSES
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
    if a.action == "gate":
        from ..evals.runner import baseline_run, gate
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
    from ..evals.runner import eval_detail, group_scores, prompt_parts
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
    from ..budget import status as budget_status
    from ..evals import scoreboard
    from ..evals.runner import run_evals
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
    from ..evals import scoreboard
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
    from . import architecture as A
    if a.check:
        missing = A.unexplained()
        for p in missing:
            print(f"  no recorded reason: {p}/  (write an ADR in docs/decisions/, or a `Why:` line in its CONTEXT.md)")
        print(f"{len(A.parts()) - len(missing)} of {len(A.parts())} parts have a recorded reason.")
        sys.exit(1 if missing and a.strict else 0)
    out = A.write()
    print(f"Wrote {out.relative_to(A.ROOT)}: {len(A.parts())} parts, {len(A.unexplained())} without a recorded reason.")


def cmd_models(a):
    from ..evals import scoreboard
    from ..paths import settings_file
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


def cmd_cache(a):
    from ..knowledge import cache
    svc = _svc()
    if a.action == "clear":
        print(f"cleared {cache.clear(svc.db.conn)} cached answers")
        return
    st = cache.stats(svc.db.conn, hours=a.hours)
    print(f"last {a.hours}h: {st['questions']} questions, {st['cache_hits']} from the cache ({st['cache_hit_rate']:.0%}), "
          f"{st['cheap_share']:.0%} of model answers on the cheap model")


def cmd_store(a):
    from .. import storage_remote as sr
    if a.action == "init":
        gone = sr.missing()
        if sr.crypto.KEY_ENV not in gone:
            print("KBOS_STORAGE_KEY is already set in .env — keeping it (it is never shown). Back it up somewhere safe.")
        elif getattr(a, "write", False):    # straight into .env: the key never appears on screen or in a transcript
            import os
            from .. import paths
            from .install import _set_env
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
    elif a.action == "cleanup":
        from ..storage_remote import archive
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
    s.add_argument("--answers", default="", help="set up from an answers file (e.g. your call notes) instead of asking")
    s.add_argument("--interview", action="store_true", help="run the setup interview again (your answers as defaults)")
    s.add_argument("--step", default="", help="ask one interview question again, e.g. --step questions")
    s.set_defaults(fn=cmd_install)

    s = sub.add_parser("acceptance", help="run your own questions from setup live and score them (--save keeps it as proof)")
    s.add_argument("--save", action="store_true", help="record the score in your proof folder (data/next-yes/)")
    s.add_argument("--compare", action="store_true", help="also run the same model without KBOS and compare (M57)")
    s.set_defaults(fn=cmd_acceptance)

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
    s.add_argument("--why", action="store_true", help="also show how the answer was made: what it used and what it left out")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("feedback", help="was an answer right? kbos feedback <answer id> good | bad \"what's actually true\"")
    s.add_argument("answer_id"); s.add_argument("verdict", choices=["good", "bad"])
    s.add_argument("correction", nargs="*", help="bad: what the right answer is (saved as your words)")
    s.set_defaults(fn=cmd_feedback)

    s = sub.add_parser("episodes", help="what happened: answers, runs, loops and revises with their outcomes")
    s.add_argument("--kind", choices=["answer", "run", "loop", "council", "revise"])
    s.add_argument("--outcome", choices=["good", "bad", "passed", "failed", "partial", "unknown"])
    s.add_argument("--limit", type=int, default=20); s.add_argument("--stats", action="store_true")
    s.set_defaults(fn=cmd_episodes)

    s = sub.add_parser("lab", help="the adapter lab (last rung, only with proof): status | dataset | approve | prepare | "
                                   "train | compare | release | rollback")
    s.add_argument("action", choices=["status", "dataset", "approve", "prepare", "train", "compare", "release", "rollback",
                                      "tasks", "promote", "demote"], nargs="?", default="status")
    s.add_argument("task", nargs="?", help="promote: the narrow job to move to a small model (intent)")
    s.add_argument("--model", help="tasks/promote: the small model, provider/model (default: [models] cheap)")
    s.add_argument("--candidate", help="compare: the Ollama model made from the adapter, e.g. ollama/kbos-candidate")
    s.add_argument("--adapter", help="release: the adapter-gguf folder from training")
    s.set_defaults(fn=cmd_lab)

    s = sub.add_parser("remember", help="save a memory")
    s.add_argument("text"); s.add_argument("--kind", default="note",
                                          choices=["preference", "fact", "commitment", "decision", "note", "thread"])
    s.add_argument("--pin", action="store_true")
    s.add_argument("--scope", default="global", help='global, or "project:<name>" / "client:<name>": only recalled there')
    s.add_argument("--from", dest="valid_from", help="applies from this date (2026-12-01); not recalled before it")
    s.add_argument("--until", help="applies until this date; after it, recalled only for questions about the past")
    s.set_defaults(fn=cmd_remember)

    s = sub.add_parser("recall", help="search or list recent memories")
    s.add_argument("query", nargs="*"); s.add_argument("--recent", action="store_true")
    s.add_argument("--days", type=int, default=7); s.add_argument("--limit", type=int, default=10)
    s.add_argument("--scope", default="global", help="also this project's/client's memories (global ones always come)")
    s.add_argument("--as-of", dest="as_of", help="what was true on this date (2026-03-01) instead of now")
    s.add_argument("--as-known", dest="as_known", action="store_true",
                   help="with --as-of: what KBOS believed on that date (before later corrections), not what was true")
    s.set_defaults(fn=cmd_recall)

    s = sub.add_parser("troubleshoot", help="guided troubleshooting: a playbook's checks rule causes in and out (M58)")
    s.add_argument("playbook", nargs="?"); s.add_argument("--list", action="store_true")
    s.add_argument("--check", action="store_true", help="validate the playbook")
    s.add_argument("--answer", action="append", help="a reading you already have: check=answer (repeatable)")
    s.add_argument("--approve", action="store_true", help="save a named cause and its fixes as an approved answer")
    s.set_defaults(fn=cmd_troubleshoot)

    s = sub.add_parser("timer", help="time saved: start <label> | stop <id> | add <label> --minutes N | came-back <id> | report [--save]")
    s.add_argument("action", nargs="?", default="report", choices=["start", "stop", "add", "came-back", "report"])
    s.add_argument("target", nargs="?"); s.add_argument("--minutes", type=float)
    s.add_argument("--baseline", action="store_true", help="the usual way, without KBOS (default: with KBOS)")
    s.add_argument("--came-back", dest="came_back", action="store_true", help="the problem came back")
    s.add_argument("--held", action="store_true", help="the fix held"); s.add_argument("--save", action="store_true")
    s.set_defaults(fn=cmd_timer)

    s = sub.add_parser("answers", help="approved answers: list | add <question> <answer> | from <answer-id> | approve <id> | retire <id>")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "from", "approve", "retire"])
    s.add_argument("a", nargs="?"); s.add_argument("b", nargs="?"); s.add_argument("--status")
    s.set_defaults(fn=cmd_answers)

    s = sub.add_parser("memory", help="memory you can check: review | approve <id> | edit <id> <text> | reject <id> | "
                                      "resolve <keep> <drop> | why <id> | confirm [id] | health | export | ladder")
    s.add_argument("action", nargs="?", default="review",
                   choices=["review", "approve", "edit", "reject", "resolve", "why", "confirm", "health", "export", "ladder"])
    s.add_argument("id", nargs="?"); s.add_argument("other", nargs="?")
    s.add_argument("--format", choices=["json", "md"], default="json", help="export: one JSON file, or a Markdown folder")
    s.add_argument("--out", help="export: where to write it")
    s.set_defaults(fn=cmd_memory)

    s = sub.add_parser("claims", help="claims: statements >= 2 independent memories agree on (list | build | approve | reject)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "build", "recheck", "approve", "reject"])
    s.add_argument("id", nargs="?"); s.add_argument("--status"); s.set_defaults(fn=cmd_claims)

    s = sub.add_parser("standing", help="standing questions per project, refreshed by sleep, approved by you "
                                        "(list | add | show | refresh | approve)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "show", "refresh", "approve"])
    s.add_argument("args", nargs="*", help="add: the question · show/refresh/approve: id")
    s.add_argument("--scope", help="global, project:<name> or client:<name>"); s.set_defaults(fn=cmd_standing)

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
    s = sub.add_parser("index-dates", help="read the dates in documents imported before M56 (resumable)")
    s.set_defaults(fn=cmd_index_dates)

    s = sub.add_parser("brainstorm", help="turn a rough idea into a short spec")
    s.add_argument("idea"); s.add_argument("--out"); s.add_argument("--provider"); s.set_defaults(fn=cmd_brainstorm)

    s = sub.add_parser("dispatch", help="send a spec to background workers")
    s.add_argument("spec"); s.add_argument("--goal"); s.add_argument("--persona", default="researcher")
    s.add_argument("--provider"); s.add_argument("--budget", type=int, help="token budget for the run (default [runtime] default_budget_tokens)")
    s.add_argument("--model", help="model id for this run (default: the provider's model)")
    s.add_argument("--force", action="store_true", help="send it even if the spec misses a done-state, constraints or questions")
    s.add_argument("--specialist", help="give every worker this specialist's lens (kbos agents list)")
    s.set_defaults(fn=cmd_dispatch)

    s = sub.add_parser("council", help="advisors argue a decision over 3 rounds, then a scored verdict: "
                       '"<decision>" | ask <seat> <q> | board | lens add|list|remove')
    s.add_argument("words", nargs="*", help="the decision, or: ask <seat> <question> · board · lens add <name> · lens list")
    s.add_argument("--quick", action="store_true", help="4 seats, 2 rounds (reversible, smaller calls)")
    s.add_argument("--seats", help="exactly these seats, e.g. offer,money,people")
    s.add_argument("--all", action="store_true", help="every seat (up to 9)")
    s.add_argument("--ship", action="store_true", help="review a build plan: CEO, engineering manager, QA lead, release engineer")
    s.add_argument("--provider")
    s.add_argument("--mode", choices=["ask", "auto", "default"], help="board: how the board is picked")
    s.add_argument("--default", help="board: your default board, e.g. strategy,offer,money")
    s.add_argument("--pillar"); s.add_argument("--question"); s.add_argument("--collection"); s.add_argument("--voice")
    s.set_defaults(fn=cmd_council)

    s = sub.add_parser("agents", help="specialist catalog: list | import <folder> | star | unstar | set <slug> --role")
    s.add_argument("action", choices=["list", "import", "star", "unstar", "set"], nargs="?", default="list")
    s.add_argument("target", nargs="?", help="import: a folder of specialist .md files · star/unstar/set: a slug")
    s.add_argument("--role", help="set: researcher | coder | analyst | writer | verifier")
    s.add_argument("--all", action="store_true", help="list: every specialist, not only the starred ones")
    s.add_argument("--search", help="list: only names/descriptions containing this")
    s.set_defaults(fn=cmd_agents)

    s = sub.add_parser("revise", help="rewrite a finished run's report with your feedback (re-verified; the old version stays)")
    s.add_argument("run_id"); s.add_argument("feedback")
    s.add_argument("--keep", action="store_true", help="also keep the feedback as a lesson for the next runs")
    s.set_defaults(fn=cmd_revise)

    s = sub.add_parser("loop", help='builder drafts, a different model judges /100, repeat until it passes: '
                       'kbos loop "<task>" --done "<the bar>"')
    s.add_argument("task", nargs="*", help="what to make (empty: list recent loops)")
    s.add_argument("--done", help='what "done" means: the bar the judge grades against')
    s.add_argument("--builder", help="cheap | default | provider/model (default [loop] builder)")
    s.add_argument("--judge", help="a different model from the builder (default [loop] judge)")
    s.add_argument("--pass", dest="pass_score", type=int, help="pass score out of 100 (default 85)")
    s.add_argument("--rounds", type=int, help="most rounds before it stops (default 4)")
    s.add_argument("--budget", type=int)
    s.set_defaults(fn=cmd_loop)

    s = sub.add_parser("lesson", help="standing rules your agents learn from you: list | add | review | approve | retire | edit")
    s.add_argument("action", choices=["list", "add", "review", "approve", "retire", "edit"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help='add: the lesson · approve/retire/edit: its id (edit: then the new text)')
    s.add_argument("--for", dest="scope", default="all", help="all | a role (writer) | team:<key> | specialist:<slug>")
    s.add_argument("--all", action="store_true", help="list: include proposed and retired")
    s.set_defaults(fn=cmd_lesson)

    s = sub.add_parser("vocab", help="business vocabulary: list | add | import | export | review | approve | retire | tag | show | graph")
    s.add_argument("action", choices=["list", "add", "import", "export", "review", "approve", "retire", "tag", "show", "graph"],
                   nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: the official name · import: a glossary file · approve/retire: an id · "
                                            "tag: document ids (default: the newest) · show: a term")
    s.add_argument("--scope", default="global", help="global | client:<name> | project:<name>")
    s.add_argument("--type", help="a type from factory/config/vocabulary/types.yaml (business-process, data-object…)")
    s.add_argument("--alt", help='synonyms, comma separated: "Salesforce, customer system"')
    s.add_argument("--def", dest="definition", help="one-sentence definition")
    s.add_argument("--out", help="export: write the glossary to this file")
    s.add_argument("--infer", action="store_true", help="tag: also let the model pick terms (from the retrieved part of the glossary only)")
    s.add_argument("--limit", type=int, default=200, help="tag: how many of the newest documents")
    s.add_argument("--all", action="store_true", help="list: include proposed and retired · export: include proposed")
    s.set_defaults(fn=cmd_vocab)

    s = sub.add_parser("contextlab", help="Context Lab: which context works, measured: suites | preview | run | list | report")
    s.add_argument("action", choices=["suites", "preview", "run", "list", "report"], nargs="?", default="suites")
    s.add_argument("target", nargs="?", help="a suite name or folder, project:<name> (a client audit), or a lab id (report)")
    s.add_argument("--strategies", help="comma separated: all, selected, selected_summary, summary_only, packet (+contracts)")
    s.add_argument("--perturbations", help='comma separated: none, noise:8, add:<file>, drop:<doc>, injection, position:middle')
    s.add_argument("--task", help="only these task ids (comma separated); preview: the task to show")
    s.add_argument("--tasks", help="project audit: the tasks file (questions + answer key)")
    s.add_argument("--repeats", type=int, default=1)
    s.add_argument("--provider"); s.add_argument("--model")
    s.add_argument("--budget", type=int, default=24000, help="estimated tokens per request; over it = infeasible, never cut")
    s.add_argument("--fresh-summary", action="store_true", help="write the summary again for every repeat (end to end)")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--full", action="store_true", help="preview: print the whole submitted system and user text")
    s.add_argument("--csv"); s.add_argument("--md", help="write the report as Markdown to this file")
    s.set_defaults(fn=cmd_contextlab)

    s = sub.add_parser("bench", help="where a request's time goes: Python steps, search, disk, model (saved in data/bench/)")
    s.add_argument("--model", action="store_true", help="also time one cheap model call (costs a call)")
    s.add_argument("--provider")
    s.add_argument("--compare", action="store_true", help="compare with the previous bench")
    s.set_defaults(fn=cmd_bench)

    s = sub.add_parser("trustbench", help="the trust benchmark: recall, stale facts, injection, approval (same cases as other systems)")
    s.add_argument("--level", nargs="*", default=["review"], choices=["gated", "review", "auto"], help="trust level(s) to run at")
    s.add_argument("--split", default="all", choices=["all", "dev", "heldout"])
    s.add_argument("--save", action="store_true", help="write quality/benchmarks/trust/results/<date>-kbos-<level>.json")
    s.add_argument("--show-heldout", action="store_true", help="also list held-out failures (not while improving KBOS)")
    s.add_argument("--min", type=float, help="fail if the held-out score is below this share (CI floor)")
    s.add_argument("--baseline", action="store_true", help="run the reference row instead: memory that keeps everything")
    s.set_defaults(fn=cmd_trustbench)

    s = sub.add_parser("tokens", help="real token counts: status | fetch (the tokenizer's encoding, once)")
    s.add_argument("action", choices=["status", "fetch"], nargs="?", default="status")
    s.add_argument("--yes", action="store_true", help="fetch even under privacy level local (no data is sent)")
    s.set_defaults(fn=cmd_tokens)

    s = sub.add_parser("work", help="your finished work: list it, or find work like a description")
    s.add_argument("words", nargs="*", help="what to look for (empty: the newest)")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_work)

    s = sub.add_parser("skill", help="skills learned from repeated success: list | review | propose | show | approve | retire | edit")
    s.add_argument("action", choices=["list", "review", "propose", "show", "approve", "retire", "edit"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="the skill id")
    s.add_argument("--file", help="edit: the SOP markdown to save as the new version")
    s.add_argument("--draft", action="store_true", help="propose: let a model write the steps (costs a model call)")
    s.add_argument("--provider")
    s.set_defaults(fn=cmd_skill)

    s = sub.add_parser("reflect", help="propose owner-model changes with evidence; approve | reject | show; rubric health")
    s.add_argument("action", choices=["run", "approve", "reject", "show"], nargs="?", default="run")
    s.add_argument("words", nargs="*", help="approve/reject: change ids")
    s.set_defaults(fn=cmd_reflect)

    s = sub.add_parser("blueprint", help="import a business-blueprint run: draft decisions + open questions as unknowns")
    s.add_argument("action", choices=["import"])
    s.add_argument("run_id")
    s.set_defaults(fn=cmd_blueprint)

    s = sub.add_parser("unknown", help="research that ends in a decision: list | add | answer | park | open")
    s.add_argument("action", choices=["list", "add", "answer", "park", "open"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="add: the question · answer/park/open: its id")
    s.add_argument("--decision", help="the decision it affects: a dec_… id, or the decision in words (opens a draft)")
    s.add_argument("--category", default="technical", choices=["product", "technical", "design"])
    s.add_argument("--evidence", help="what evidence would answer it")
    s.add_argument("--test", help="the cheapest way to get that evidence")
    s.add_argument("--due", help="time limit: YYYY-MM-DD or 3d / 2w / 1m")
    s.add_argument("--scope", default="global", help="global | client:<name> | project:<name>")
    s.add_argument("--finding", help="answer: what you found")
    s.add_argument("--outcome", choices=["proceed", "change", "stop"], help="answer: what the finding means")
    s.add_argument("--revisit", help="answer: what would make you revisit the decision")
    s.add_argument("--next", help="answer: the next step, added to the board")
    s.add_argument("--done-when", dest="done_when", help="answer: how you'll know the next step is done")
    s.add_argument("--all", action="store_true", help="list: answered and parked too")
    s.set_defaults(fn=cmd_unknown)

    s = sub.add_parser("goal", help="standing objectives the director plans with: list | add | done | drop")
    s.add_argument("action", choices=["list", "add", "done", "drop"], nargs="?", default="list")
    s.add_argument("words", nargs="*"); s.add_argument("--all", action="store_true")
    s.set_defaults(fn=cmd_goal)

    s = sub.add_parser("remote", help="your phone over Tailscale: tailscale | status | qr | off")
    s.add_argument("action", choices=["tailscale", "status", "qr", "off"], nargs="?", default="status")
    s.set_defaults(fn=cmd_remote)

    s = sub.add_parser("notify", help="phone alerts through your Telegram bot: test | now")
    s.add_argument("action", choices=["test", "now"], nargs="?", default="test")
    s.set_defaults(fn=cmd_notify)

    s = sub.add_parser("nudges", help="what KBOS said on its own: list | run | do|done|later|less|always <id>")
    s.add_argument("action", nargs="?", default="list", choices=["list", "run", "do", "done", "later", "less", "always"])
    s.add_argument("id", nargs="?")
    s.add_argument("--index", type=int, default=0, help="which action, for do / always")
    s.add_argument("--all", action="store_true", help="also the ones held for the next digest")
    s.set_defaults(fn=cmd_nudges)

    s = sub.add_parser("listen", help="a wake word on this PC: say it, then talk (needs kbos[wake])")
    s.add_argument("--phrase", default="", help="openWakeWord model name or .onnx path (default [voice] wake_phrase)")
    s.add_argument("--threshold", type=float, default=0.5)
    s.add_argument("--url", default="", help="KBOS address (default this PC)")
    s.set_defaults(fn=cmd_listen)

    s = sub.add_parser("voice", help="voice: status | compare <folder> (measure an engine on your recordings)")
    s.add_argument("action", nargs="?", default="status", choices=["status", "compare"])
    s.add_argument("folder", nargs="?")
    s.add_argument("--engine", default="all", help="local | gemini_live | all (default: every engine that may run)")
    s.set_defaults(fn=cmd_voice)

    s = sub.add_parser("failures", help="the mistake log: list | add | weekly (repeats → proposed rules) | resolve")
    s.add_argument("action", nargs="?", default="list", choices=["list", "add", "weekly", "resolve"])
    s.add_argument("--open", action="store_true", help="list: only the ones that aren't a rule yet")
    s.add_argument("--task", default=""); s.add_argument("--did", default=""); s.add_argument("--should", default="")
    s.add_argument("--fix", default=""); s.add_argument("--agent", default=""); s.add_argument("--client", default="internal")
    s.add_argument("--category", default="other", help="wrong-fact | hallucinated-source | ignored-instruction | wrong-tool | "
                   "unsafe-action | prompt-injection-followed | leaked-data | cost-overrun | incomplete | bad-format | other")
    s.add_argument("--severity", type=int, default=2, choices=range(1, 6), help="1 cosmetic … 4 money/data/trust damaged, 5 irreversible")
    s.add_argument("--caught-by", default="you"); s.add_argument("--key", default=""); s.add_argument("--rule", default="")
    s.set_defaults(fn=cmd_failures)

    s = sub.add_parser("review", help="an AI review of your diff that fails closed (local model by default)")
    s.add_argument("--staged", action="store_true", help="review what's staged (default: uncommitted changes)")
    s.add_argument("--range", default="", help="a git range, e.g. main...HEAD")
    s.add_argument("--push", action="store_true", help="what a push would send (the pre-push hook uses this)")
    s.add_argument("--sign-off", action="store_true", help="confirm the 4-line checklist for a sensitive change")
    s.add_argument("--install-hook", action="store_true", help="review every git push first")
    s.set_defaults(fn=cmd_review)

    s = sub.add_parser("pitch", help="a pitch for one person from your proof folder (data/next-yes/): only claims you can back up")
    s.add_argument("who", nargs="?", default="", help='who it is for, e.g. "Harbor Plumbing owner"')
    s.add_argument("--kind", choices=["customer", "funder", "boss", "users"], default="customer")
    s.add_argument("--ask", default="", help='the yes you want, e.g. "a paid 30-day pilot"')
    s.add_argument("--opportunity", default="", help="a file in next-yes/opportunities/ (or a path) to answer")
    s.add_argument("--may-name", action="store_true", help="also use ASK FIRST claims (you have their permission)")
    s.add_argument("--provider", default=None, help="model provider (default: your default)")
    s.add_argument("--check", action="store_true", help="list usable claims and gaps; no model call")
    s.set_defaults(fn=cmd_pitch)

    s = sub.add_parser("log", help="write the Agent Daily Log to your vault now: kbos log [today|YYYY-MM-DD]")
    s.add_argument("day", nargs="?", default="today")
    s.set_defaults(fn=cmd_log)

    s = sub.add_parser("board", help="the shared board: Inbox → Next → Doing → Waiting → Done, for people and agents")
    s.add_argument("action", nargs="?", choices=["list", "next"], default="list", help="next: the first card nothing blocks")
    s.add_argument("--status", choices=["inbox", "next", "doing", "waiting", "done"]); s.add_argument("--mine", action="store_true")
    s.set_defaults(fn=cmd_board)

    s = sub.add_parser("secure", help="security crew: audit <folder> (static rules, --variants <id>, --triage) | probe (your own KBOS on 127.0.0.1, GET only) | encrypt-db | decrypt-db")
    s.add_argument("action", choices=["audit", "probe", "encrypt-db", "decrypt-db"])
    s.add_argument("target", nargs="?", help="audit: the folder (default .) · probe: base URL (default this KBOS)")
    s.add_argument("--rule", help="only this rule id"); s.add_argument("--variants", metavar="FINDING_ID")
    s.add_argument("--triage", action="store_true", help="ask the local model whether each finding is real (capped at 20)")
    s.add_argument("--limit", type=int, default=60)
    s.set_defaults(fn=cmd_secure)

    s = sub.add_parser("debt", help="shortcuts agents took on purpose: list [--all] | resolve <id> | add <note> [--path]")
    s.add_argument("action", nargs="?", choices=["list", "resolve", "add"], default="list")
    s.add_argument("id", nargs="?", help="resolve: the debt id · add: the note")
    s.add_argument("--path"); s.add_argument("--all", action="store_true", help="include paid-back ones")
    s.set_defaults(fn=cmd_debt)

    s = sub.add_parser("design", help="the design gate by hand: design check <file or folder> [--advice]")
    s.add_argument("action", choices=["check"]); s.add_argument("path")
    s.add_argument("--advice", action="store_true", help="also list raw colours that should be tokens")
    s.add_argument("--limit", type=int, default=80)
    s.set_defaults(fn=cmd_design)

    s = sub.add_parser("spec", help='idea → constitution → spec → plan → tasks, one editable file each: kbos spec "<idea>" | '
                                    "list | show|next|board <id> | split <id> <task>")
    s.add_argument("words", nargs="*")
    s.add_argument("--project", default=""); s.add_argument("--provider")
    s.add_argument("--all", action="store_true", help="run every remaining stage without stopping")
    s.add_argument("--agent", help="board: assign every card to this agent and mark it agent-ready")
    s.set_defaults(fn=cmd_spec)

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

    s = sub.add_parser("connect", help="connectors: any MCP server as KBOS tools + knowledge "
                                       "(list|add|remove|on|off|test|tools|sync|import|notebooklm|gmail|claude-code)")
    s.add_argument("action", choices=["list", "add", "remove", "on", "off", "test", "tools", "sync", "import", "notebooklm",
                                      "gmail", "claude-code"], nargs="?", default="list")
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
    s.add_argument("--account", help="gmail: a label for the mailbox you sign in to (default personal; repeat for more)")
    s.add_argument("--hook", action="store_true", help="claude-code: start every session with your KBOS brief (shows the change, asks first)")
    s.add_argument("--remove", action="store_true", help="claude-code: remove the session-start and observer hooks")
    s.set_defaults(fn=cmd_connect)

    s = sub.add_parser("context", help="the brief an AI tool gets at session start for this folder: project memory, standing "
                                       "answers, preferences, promises due (SQLite only, fast)")
    s.add_argument("--for-hook", action="store_true", help="wrapped as evidence for a Claude Code SessionStart hook; silent on any error")
    s.add_argument("--cwd", help="the folder (default: the current one)")
    s.add_argument("--max-tokens", type=int, default=600); s.set_defaults(fn=cmd_context)

    s = sub.add_parser("observer", help="the session observer (M67): status | label [<id> yes|no] | speak | quiet; "
                                        "log-only until 50 labelled offers are 70%% useful")
    s.add_argument("action", choices=["status", "label", "speak", "quiet"], nargs="?", default="status")
    s.add_argument("words", nargs="*", help="label: the offer id, then yes or no")
    s.set_defaults(fn=cmd_observer)

    s = sub.add_parser("notebook", help="NotebookLM (after `kbos connect notebooklm`): list | ask <notebook> <question> | "
                                        "studio <notebook> <report|quiz|flashcards|mind_map|data_table|audio|video|slide_deck|infographic>")
    s.add_argument("action", choices=["list", "ask", "studio"], nargs="?", default="list")
    s.add_argument("words", nargs="*", help="ask: notebook (title or id) then the question · studio: notebook then the type")
    s.add_argument("--prompt", default="", help="studio: what to focus on")
    s.set_defaults(fn=cmd_notebook)

    s = sub.add_parser("computer", help="this computer: show | scan | suggest | access read|commands|full")
    s.add_argument("action", choices=["show", "scan", "suggest", "access"], nargs="?", default="show"); s.add_argument("level", nargs="?")
    s.set_defaults(fn=cmd_computer)

    s = sub.add_parser("privacy", help="what KBOS stores and where it goes: report [--out] | erase \"<name>\" --preview / --yes --token")
    s.add_argument("action", choices=["report", "erase"]); s.add_argument("name", nargs="?")
    s.add_argument("--out"); s.add_argument("--yes", action="store_true"); s.add_argument("--token")
    s.add_argument("--documents", help="erase: all, or comma-separated document ids to delete too")
    s.set_defaults(fn=cmd_privacy)

    s = sub.add_parser("launch", help="before you launch something you built: check <folder> | prompts <folder> (security + business protection)")
    s.add_argument("action", choices=["check", "prompts"]); s.add_argument("folder")
    s.add_argument("--answer", action="append", help="id=yes|no for what only you can say (saved for next time)")
    s.set_defaults(fn=cmd_launch)

    s = sub.add_parser("grant", help="access that ends: kbos grant computer commands|full --job \"…\" --for 2h | connector:<name> --job | list | end <id>")
    s.add_argument("scope", nargs="?", help="computer | connector:<name> | list | end")
    s.add_argument("level", nargs="?", help="computer: commands | full · end: the grant id")
    s.add_argument("--job", help="the one written job this access is for")
    s.add_argument("--for", dest="time", default="60m", help="time limit: 30m, 2h, 1d (default 60m)")
    s.add_argument("--run", help="only this run gets it, and it ends when the run finishes")
    s.add_argument("--all", action="store_true", help="list: include ended grants")
    s.set_defaults(fn=cmd_grant)

    s = sub.add_parser("phone", help="this phone (iPhone via Shortcuts): show | access off|capture|sync|act")
    s.add_argument("action", choices=["show", "access"], nargs="?", default="show"); s.add_argument("level", nargs="?")
    s.set_defaults(fn=cmd_phone)

    s = sub.add_parser("grade", help="grade a file or a run's report against a rubric in factory/rubrics/ (`kbos grade list`)")
    s.add_argument("rubric"); s.add_argument("target", nargs="?"); s.add_argument("--provider"); s.set_defaults(fn=cmd_grade)

    s = sub.add_parser("monitor", help="watch a run live"); s.add_argument("run_id")
    s.add_argument("--no-follow", action="store_true"); s.set_defaults(fn=cmd_monitor)

    s = sub.add_parser("runs", help="list recent runs (--archive <run> zips a run's delivered files)")
    s.add_argument("--limit", type=int, default=15); s.add_argument("--archive", metavar="RUN_ID")
    s.set_defaults(fn=cmd_runs)

    s = sub.add_parser("team", help="saved teams (swarms): list | show <key> | run <key> --var k=v | new <key> [--from] "
                       '| schedule <key> "mon 08:00" [--off]')
    s.add_argument("action", choices=["list", "show", "run", "new", "schedule"], nargs="?", default="list")
    s.add_argument("key", nargs="?", default="")
    s.add_argument("when", nargs="?", help='schedule: "mon 08:00", "daily 07:30", "weekdays 09:00", "1st 09:00"')
    s.add_argument("--var", action="append", help="name=value for the team's {vars} (repeat)")
    s.add_argument("--provider"); s.add_argument("--budget", type=int)
    s.add_argument("--from", dest="base", help="new: copy this team")
    s.add_argument("--from-run", dest="from_run", help="new: turn a finished run's crew into a team")
    s.add_argument("--off", action="store_true", help="schedule: remove it")
    s.set_defaults(fn=cmd_team)

    s = sub.add_parser("update", help="update KBOS safely: --check | (from git) | --from <folder|zip> | --rollback")
    s.add_argument("--check", action="store_true", help="only say whether a newer version exists and what changed")
    s.add_argument("--from", dest="source", default="", help="a folder or .zip of a newer KBOS (default: git remote)")
    s.add_argument("--yes", action="store_true", help="don't ask (backups still happen)")
    s.add_argument("--rollback", action="store_true", help="undo the last update from its backup")
    s.add_argument("--no-build", action="store_true", help="skip reinstalling Python and rebuilding the dashboard")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("answer", help="answer a worker's question / approve a spec")
    s.add_argument("run_id"); s.add_argument("answer"); s.add_argument("--task"); s.set_defaults(fn=cmd_answer)

    s = sub.add_parser("cancel", help="cancel a run"); s.add_argument("run_id"); s.set_defaults(fn=cmd_cancel)
    s = sub.add_parser("retry", help="requeue a failed task"); s.add_argument("task_id"); s.set_defaults(fn=cmd_retry)

    s = sub.add_parser("eval", help="run evals (synthetic cases, or --golden: real questions on your own library)")
    s.add_argument("action", choices=["run", "golden", "gate", "compare", "prompts"]); s.add_argument("sub", nargs="?", choices=["list", "add", "draft"], default="list")
    s.add_argument("--models", help='compare: "provider/model,provider/model" on the same offline suite')
    s.add_argument("--label", default=""); s.add_argument("--provider"); s.add_argument("--only")
    s.add_argument("--golden", action="store_true", help="run: your golden set (data/evals/golden.yaml) against your real library")
    s.add_argument("--strict", action="store_true", help="run: exit 2 if any case fails (CI)")
    s.add_argument("--question"); s.add_argument("--doc", action="append", help="golden add: the answer must cite this document (title part)")
    s.add_argument("--fact", action="append", help="golden add: the answer must contain this"); s.add_argument("--abstain", action="store_true")
    s.add_argument("--n", type=int, default=25); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_eval)

    s = sub.add_parser("architecture", help="draw KBOS (docs/architecture/map.md) with why each part exists; --check lists parts with no recorded reason")
    s.add_argument("--check", action="store_true"); s.add_argument("--strict", action="store_true", help="check: exit 1 if any part lacks a reason")
    s.set_defaults(fn=cmd_architecture)

    s = sub.add_parser("models", help="model value scoreboard: score (pass rate per $, output tokens per task, real use) | use <role> <provider/model>")
    s.add_argument("action", nargs="?", choices=["score", "use"], default="score")
    s.add_argument("role", nargs="?"); s.add_argument("ref", nargs="?")
    s.set_defaults(fn=cmd_models)

    s = sub.add_parser("sync", help="re-import the folders in [knowledge] sync (new/changed files only)")
    s.add_argument("--plan", action="store_true", help="dry run: show what would be imported and skipped, write nothing")
    s.add_argument("--full", action="store_true", help="re-read every folder (ignore the saved folder listings)")
    s.set_defaults(fn=cmd_sync)

    s = sub.add_parser("projects", help="your projects, most recently changed first (labels from folders)")
    s.add_argument("--limit", type=int, default=40)
    s.add_argument("--relabel", action="store_true", help="recompute every file's project label first")
    s.set_defaults(fn=cmd_projects)

    s = sub.add_parser("wiki", help="the LLM-maintained wiki: status | compile | lint | log | layout | fix-titles")
    s.add_argument("action", choices=["status", "compile", "build", "lint", "log", "layout", "fix-titles"],
                   help="build = compile every project's key docs (A) and then all your own docs (B), as one job · "
                        "layout = the vault's router, folder CONTEXT.md files, catalog shards and log rotation · "
                        "fix-titles = retitle pages with broken titles and rewrite links to them")
    s.add_argument("--dry-run", action="store_true", help="fix-titles: list what would change, change nothing")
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

    s = sub.add_parser("graph", help="query a project graph: explain <name> | path <a> <b> | ask <question> | "
                                     "impact [files] (what your change touches) | symbol <name> | list")
    s.add_argument("action", choices=["explain", "path", "ask", "impact", "symbol", "list"])
    s.add_argument("--depth", type=int, default=2, help="impact: how many hops out from the changed files")
    s.add_argument("terms", nargs="*")
    s.add_argument("--graph", help="graph name, folder, or graph.json (default: the folder you're in, else the last built)")
    s.add_argument("--max-nodes", type=int, default=40, help="ask: size of the returned subgraph")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_graph)

    s = sub.add_parser("maintenance", help="apply retention policy (factory/config/policies/retention.yaml)")
    s.set_defaults(fn=cmd_maintenance)

    s = sub.add_parser("cache", help="answer cache: stats | clear (repeated questions answered instantly, $0)")
    s.add_argument("action", choices=["stats", "clear"], nargs="?", default="stats")
    s.add_argument("--hours", type=int, default=24)
    s.set_defaults(fn=cmd_cache)

    s = sub.add_parser("mcp", help="serve KBOS tools to Claude Code / Claude Desktop over MCP (stdio)")
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("store", help="Telegram storage: init | status | upload <path> | restore <id> | backup | sync | recover | cleanup")
    s.add_argument("action", choices=["init", "status", "upload", "restore", "backup", "sync", "recover", "cleanup"])
    s.add_argument("--yes", action="store_true", help="cleanup: really delete the leftover copies it lists")
    s.add_argument("target", nargs="?", help="upload: a file path · restore: a stored file id")
    s.add_argument("--out", help="restore/recover: where to write the file (default data/restored/; runs go back to data/runs/)")
    s.add_argument("--write", action="store_true", help="init: write the new key into .env without showing it")
    s.set_defaults(fn=cmd_store)

    s = sub.add_parser("google-auth", help="authorize Google Calendar/Docs (one time)")
    s.set_defaults(fn=cmd_google_auth)
    return p


def _addons_off() -> dict[str, str]:
    """CLI command → add-on, for add-ons that are off in your settings (none if settings can't be read)."""
    from ..features import cli_off
    try:
        from ..config import get_settings
        return cli_off(get_settings())
    except Exception:  # noqa: BLE001 - broken settings: `kbos doctor` must still run and say why
        return {}


def _hide(parser: argparse.ArgumentParser, off: dict[str, str]) -> None:
    """Take add-ons that are off out of `kbos --help`; the commands still parse, then explain themselves."""
    if not off:
        return
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            action._choices_actions = [a for a in action._choices_actions if a.dest not in off]
            action.metavar = "{" + ",".join(c for c in action.choices if c not in off) + "}"


def main(argv: list[str] | None = None) -> None:
    for stream_ in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(stream_, "reconfigure"):
            stream_.reconfigure(encoding="utf-8", errors="replace")
    setup_logging("WARNING")
    parser = build_parser()
    off = _addons_off()
    _hide(parser, off)
    args = parser.parse_args(argv)
    if args.cmd in off:                     # KBOS Slim Core (M68): an add-on that is off says how to turn it on
        from ..features import message
        sys.exit(message(off[args.cmd]))
    from ..storage.db import MigrationFailed
    try:
        args.fn(args)
    except MigrationFailed as exc:          # rolled back and recorded: say what to do instead of a traceback
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
