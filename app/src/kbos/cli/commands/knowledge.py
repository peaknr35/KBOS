"""`kbos` commands: projects, ask, feedback, lab, episodes, graphify, graph, wiki, claims.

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


def cmd_projects(a):
    svc = _svc()
    if a.relabel:
        from ...jobs import Job
        with Job(svc, "Label documents by project", unit="documents") as job:
            r = svc.knowledge.relabel(progress=lambda i, n, t: job.progress(i, current=t, total=n))
            job.log(f"{r['relabelled']} of {r['documents']} documents (re)labelled")
        print(f"Labels: {r}")
    for p in svc.knowledge.projects(a.limit):
        print(f"{p['last_change'][:10]}  {p['project'][:44]:44} {p['files']:>6} files  latest: {(p['recent'][0]['title'] if p['recent'] else '')[:50]}")


def cmd_ask(a):
    from ...knowledge.answer import answer_stream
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
                    from ...knowledge.provenance import render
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
    from ...memory.episodic.feedback import FeedbackError, give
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
    from ...config import save_section
    from ...lab import judgments as J
    from ...lab import small
    from ...paths import settings_file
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

    from ... import lab
    from ...lab import dataset, release, train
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
            from ...evals.runner import run_evals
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
    from ...lab.release import ReleaseError
    from ...lab.train import LabError
    return (LabError, ReleaseError)


def cmd_episodes(a):
    from ...memory.episodic import episodes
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
    from ...config import get_settings
    from ...graphify import build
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
    from ...config import get_settings
    from ...graphify import find_graph, list_graphs
    from ...graphify import query as q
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

    from ...wiki.layout import bad_titles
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
        from ...wiki.compile import build
        r = asyncio.run(build(svc, max_cost=a.max_cost or 5.0, phases=a.phases, concurrency=max(1, a.concurrency),
                              skip=tuple(a.skip or ())))
        print(f"Done: {r}  ·  {len(svc.wiki.pages())} pages in {svc.wiki.root}")
    else:  # compile
        from ...wiki.compile import candidates, compile_document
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
    from ...memory.semantic import claims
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
        if c is None:
            sys.exit(f"kbos: no claim {a.id}")
        claims.publish(conn, note=f"claim {a.action}d by you")
        print(f"{c['status']}: {c['statement']}")
    else:
        for c in claims.list_claims(conn, status=a.status):
            print(f"{c['id']}  {c['status']:13} r{c['revision']} · {len(c['sources'])} sources · {c['min_trust']:6} {c['statement'][:90]}")


def cmd_icm(a):
    """kbos icm list | show <project> [folder] | moves <project> | apply <project> --folder <path> | --all | undo <project>
    | rebuild <folder> (M75: the ICM map of each ingested folder; moves only on your word)."""
    from pathlib import Path
    from ...knowledge import icm
    svc = _svc()
    base = svc.settings.icm_dir
    if a.action == "list":
        rows = icm.maps(base)
        for r in rows:
            roles = " · ".join(f"{k} {v}" for k, v in r["roles"].items() if v)
            print(f"{r['project']:30} {r['built_at'][:10]}  {roles}  ({r['root']})")
        print("" if rows else "no maps yet: every folder you ingest gets one (kbos ingest <folder>)")
        return
    if a.action == "rebuild":
        if not a.target:
            sys.exit("kbos icm rebuild <folder>")
        root = Path(a.target).expanduser().resolve()
        if not root.is_dir():
            sys.exit(f"kbos: {root} isn't a folder")
        print(json.dumps(svc.knowledge.map_icm(root, svc.knowledge.plan(root)), indent=2))
        return
    if not a.target:
        sys.exit(f"kbos icm {a.action} <project>   (kbos icm list shows them)")
    m = icm.load(base, a.target)
    if not m:
        sys.exit(f"kbos: no ICM map for '{a.target}' (kbos icm list)")
    folder_dir = base / icm.slug(Path(m["root"]))
    if a.action == "show":
        if a.folder is None:
            print(icm.render_router(m))
            return
        f = next((x for x in m["folders"] if x["path"].lower() == a.folder.strip("/").lower()), None)
        if not f:
            sys.exit(f"kbos: no folder '{a.folder}' in the map of {m['project']}")
        print(icm.render_folder(m, f))
        return
    moves = icm.plan_moves(m)
    if a.action == "moves":
        if not moves:
            print("no moves proposed: nothing dead or misplaced outside git repositories")
            return
        groups: dict = {}
        for mv in moves:
            groups.setdefault(mv["group"], []).append(mv)
        for g, items in groups.items():
            print(f"\n{g}  ({len(items)})")
            for mv in items:
                print(f"  {mv['from']}  →  {mv['to']}   ({mv['role']}: {mv['why']})")
        print(f"\nNothing has moved. Approve one folder: kbos icm apply {m['project']} --folder <folder>  (or --all)")
        return
    if a.action == "apply":
        if a.folder is None and not a.all:
            sys.exit(f"kbos icm apply {m['project']} --folder <folder>   (or --all); see kbos icm moves {m['project']}")
        r = icm.apply(m, moves, None if a.all else a.folder.strip("/") or ".", folder_dir)
        print(f"moved {len(r['moved'])} file(s)" + (f", skipped {len(r['skipped'])}" if r["skipped"] else "")
              + (f". Undo: kbos icm undo {m['project']}" if r["undo"] else ""))
        if r["moved"]:
            root = Path(m["root"])
            svc.knowledge.prune(root)
            svc.knowledge.ingest_path(root)                 # KBOS follows the new paths, and the map is rebuilt
        return
    if a.action == "undo":
        r = icm.undo(folder_dir)
        print(r.get("note") or f"restored {len(r['restored'])} file(s)" + (f", {len(r['skipped'])} left (moved or taken since)" if r["skipped"] else ""))
        if r.get("restored"):
            root = Path(r["root"])
            svc.knowledge.prune(root)
            svc.knowledge.ingest_path(root)
