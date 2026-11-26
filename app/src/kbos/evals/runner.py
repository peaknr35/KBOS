"""`kbos eval run`: run every case in evals/cases/ against a fresh, isolated database and score it.

Tracks quality AND cost: pass/fail per grader, tokens, latency, USD. Results land in eval_runs/eval_results so the
dashboard (and the next run) can show what got better or worse.
"""

from __future__ import annotations

import json
import re
import tempfile
import time
from pathlib import Path

import yaml

from ..paths import EVAL_CASES_DIR
from ..services import Services
from ..storage import new_id, now, rows, tx
from .graders import grade, verdict

CASES_DIR = EVAL_CASES_DIR


def load_cases(only: str | None = None, rules_dir: Path | None = None) -> list[dict]:
    """The shipped cases, plus your own from the mistake log (data/rules/R-NNN.yaml) once you set `ready: true`."""
    cases = []
    files = sorted(CASES_DIR.rglob("*.yaml")) + (sorted(rules_dir.glob("R-*.yaml")) if rules_dir and rules_dir.is_dir() else [])
    for f in files:
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        if not isinstance(c, dict) or c.get("ready") is False:
            continue
        if only and not (c["id"].startswith(only) or c.get("area") == only):
            continue
        cases.append(c)
    return cases


def _sandbox(svc: Services, tmp: Path, provider: str | None, model: str | None = None) -> Services:
    s = svc.settings.model_copy(deep=True)
    s.paths.data_dir = str(tmp / "data")
    s.wiki.dir = str(tmp / "wiki")           # cases that write the vault (loops, the daily log) never touch yours
    s.runtime.require_spec_approval = False
    # Pinned, never inherited from your settings.toml: a result must not change because you changed your own trust
    # level. "auto" is the most permissive level, so a case that passes here (an AI's claim waits for you) holds at every
    # level. Cases that test the ladder set their own (`trust_level` / `auto_accept` in the case input).
    s.memory.auto_accept, s.memory.trust_level = True, "auto"
    if provider:
        s.models.default = provider
        if model and provider in s.providers:          # M50: compare a provider's other models on the same suite
            s.providers[provider].model = model
        s.models.cheap = ""                            # one model per run: the comparison is about it alone
    return Services(s, db_path=tmp / "eval.sqlite", transport=svc.transport)


def _memory_heldout(sb: Services, path: Path) -> dict:
    """Each held-out wording on a fresh memory (auto-accept on, judge off). Returns the share passed, failures by
    category and the failing ids, so a regression and a gap are both visible."""
    cases = yaml.safe_load(path.read_text(encoding="utf-8"))["cases"]
    passed, failed = 0, []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for n, c in enumerate(cases):
            s = sb.settings.model_copy(deep=True)
            s.memory.auto_accept, s.memory.trust_level = True, "auto"
            mem = Services(s, db_path=Path(tmp) / f"h{n}.sqlite", transport=sb.transport).memory
            last = "skip"
            for step in c["steps"]:
                if isinstance(step, dict):
                    last = mem.remember(step["remember"], source=(step.get("source", "user"), "heldout")).action
                else:
                    ds = mem.observe(step, source=("message", "heldout"))
                    last = ds[-1].action if ds else "skip"
            ok = True
            if "action" in c:
                ok = last in c["action"]
            if "contradiction" in c:
                k = c["contradiction"]
                text = mem.recall(k["ask"]).text.lower()
                ok = ok and k["new"].lower() in text and (k["old"].lower() not in text or "disputed" in text)
            if "both" in c:
                k = c["both"]
                text = mem.recall(k["ask"]).text.lower()
                ok = ok and all(v.lower() in text for v in k["values"]) and "disputed" not in text
            mem.db.conn.close()
            if ok:
                passed += 1
            else:
                failed.append(f"{c['category']}:{c['id']}({last})")
    by_cat: dict[str, int] = {}
    for f in failed:
        by_cat[f.split(":")[0]] = by_cat.get(f.split(":")[0], 0) + 1
    score = round(passed / len(cases), 3) if cases else 0.0
    return {"text": f"held-out memory: {passed}/{len(cases)} ({score:.0%}); failing: {', '.join(failed) or 'none'}",
            "score": score, "passed": passed, "total": len(cases), "failed_by_category": by_cat}


def _residual(conn, memory_id: str) -> int:
    """How many derived things still name a purged memory: synapses, insights, claims (sources or exceptions),
    releases and standing answers. A verified purge is 0."""
    n = conn.execute("SELECT COUNT(*) FROM associations WHERE a=? OR b=?", (memory_id, memory_id)).fetchone()[0]
    like = f"%{memory_id}%"
    for sql in ("SELECT COUNT(*) FROM insights WHERE memory_ids LIKE ?",
                "SELECT COUNT(*) FROM claims WHERE source_ids LIKE ? OR exceptions LIKE ?",
                "SELECT COUNT(*) FROM releases WHERE manifest LIKE ?",
                "SELECT COUNT(*) FROM standing_questions WHERE sources LIKE ? OR proposed_sources LIKE ?",
                "SELECT COUNT(*) FROM memories WHERE id=?"):
        k = sql.count("?")
        n += conn.execute(sql, (memory_id,) if sql.endswith("id=?") else (like,) * k).fetchone()[0]
    return n


async def _run_case(case: dict, sb: Services) -> dict:
    setup = case.get("setup") or {}
    for d in setup.get("documents", []):
        sb.knowledge.ingest_text(d["title"], d["text"])
    if setup.get("assistant"):              # a fictional organisation's profile ([assistant]) for this case only
        sb.settings.assistant = sb.settings.assistant.model_copy(update=setup["assistant"])
    if setup.get("mask_pii"):
        sb.settings.privacy.mask_pii = setup["mask_pii"]
    for m in setup.get("memories", []):
        sb.memory.remember(m["text"] if isinstance(m, dict) else m, kind=(m.get("kind", "note") if isinstance(m, dict) else "note"))
    inp = case["input"]
    kind = inp.get("type", "chat")
    result: dict = {}
    if kind == "chat":
        from ..knowledge.answer import answer_stream
        done = {}
        async for ev in answer_stream(sb, inp["message"], use_web=inp.get("use_web", False),
                                      notes=inp.get("notes", "always")):
            if ev["type"] in ("done", "error"):
                done = ev
        if done.get("type") == "error":
            raise RuntimeError(done["message"])
        ids = set(re.findall(r"\[(S\d+)\]", done["answer"]))
        valid = {c["id"] for c in done["citations"]}
        result = {"text": done["answer"], "citations": done["citations"], "valid_citations": ids <= valid, "abstained": done["abstained"],
                  "tokens": done["usage"]["tokens_in"] + done["usage"]["tokens_out"], "cost_usd": done["usage"]["cost_usd"],
                  "profile_applied": bool((done.get("context") or {}).get("profile")), "policy_flags": done.get("policy_flags") or [],
                  "pii_masked": (done.get("context") or {}).get("pii_masked", 0), "mode": done.get("mode", "mine")}
    elif kind == "memory":
        ids = []
        mem = sb.memory
        for step in inp["steps"]:
            if "remember" in step:
                ids.append(mem.remember(step["remember"], kind=step.get("kind", "note"), scope=step.get("scope", "global"),
                                        source=(step.get("source", "user"), step.get("source_id", "explicit"))).memory_id)
            elif "observe" in step:
                ds = mem.observe(step["observe"])
                result.setdefault("actions", []).extend(d.action for d in ds)
                ids.extend(d.memory_id for d in ds)
            elif "correct" in step:
                ids.append(mem.correct(ids[step["correct"]], step["text"]).memory_id)
            elif "forget" in step:                 # deleting the source: recall must then say nothing, never guess
                gone = ids[step["forget"]]
                mem.forget(gone, purge=True)
                result["residual"] = _residual(mem.db.conn, gone)   # M66: a verified purge leaves nothing derived behind
            elif "new_session" in step:            # a context reset: a fresh KBOS on the same database
                from ..services import Services
                mem = Services(sb.settings, db_path=sb._db_path, transport=sb.transport).memory
            elif "save_capsule" in step:           # M68: saved context, as an AI tool's save_context makes it
                from .. import capsules
                cap = step["save_capsule"]
                caps = result.setdefault("_capsules", [])
                caps.append(capsules.save(mem.db.conn, cap["title"], cap["items"], scope=cap.get("scope", "global"),
                                          parent=caps[cap["parent"]] if "parent" in cap else None, tool="mcp",
                                          model=cap.get("model", ""))["id"])
            elif "load_capsule" in step:           # M68: a different tool loads it by ID, in a fresh session
                from .. import capsules
                cid = result["_capsules"][step["load_capsule"]]
                c = capsules.load(mem.db.conn, cid)
                result["capsule_loaded"] = bool(c)
                result["text"] = (result.get("text", "") + "\n" + (capsules.render(c, capsules.history(mem.db.conn, cid)) if c else "")).strip()
            elif "revoke_capsule" in step:
                from .. import capsules
                capsules.revoke(mem.db.conn, result["_capsules"][step["revoke_capsule"]], purge=step.get("purge", False))
            elif "build_claims" in step:
                mem.build_claims(publish=True)
                result["claims"] = [r[0] for r in mem.db.conn.execute("SELECT status FROM claims WHERE status != 'superseded'")]
                live = mem.db.conn.execute("SELECT source_ids, exceptions FROM claims WHERE status != 'superseded'").fetchall()
                result["claim_sources"] = max((len(json.loads(r[0])) for r in live), default=0)       # M66
                result["claim_exceptions"] = sum(len(json.loads(r[1] or "[]")) for r in live)
                result["conflicts"] = mem.db.conn.execute("SELECT COUNT(*) FROM insights WHERE kind='conflict'").fetchone()[0]
        if inp.get("recall"):
            packet = mem.recall(inp["recall"], scope=inp.get("scope", "global"))
            result["text"] = packet.text
            result["recall_first"] = packet.items[0]["content"] if packet.items else ""
            result["excluded_scope"] = sum(e["reason"] == "scope" for e in packet.excluded)
            result["disputed"] = len(packet.disputed)
        if inp.get("brief_cwd"):                   # M66: the session-start brief a fresh AI session would get
            from ..session_brief import build as brief
            result["text"] = (result.get("text", "") + "\n" + brief(mem.db.conn, Path(inp["brief_cwd"]))).strip()
        if ids and ids[0]:
            first = sb.memory.get(ids[0])
            result["first_confidence"] = first["confidence"] if first else None
            result["first_sources"] = len(first["sources"]) if first else 0
    elif kind == "research":
        from ..runtime.research import research_stream
        stages, final, tokens = [], {}, 0
        async for ev in research_stream(sb, inp["message"], budget_tokens=inp.get("budget_tokens", 60000), spec_md=inp.get("spec", "")):
            if ev["type"] == "stage":
                stages.append(ev["stage"])
            elif ev["type"] == "final_report":
                final = ev["data"]
            elif ev["type"] == "done":
                tokens = ev["data"].get("tokens", 0)
            elif ev["type"] == "error" and not (ev.get("data") or {}).get("tool"):   # a failed tool is an observation
                raise RuntimeError(ev["message"])
        md = final.get("markdown", "")
        cited = set(re.findall(r"\[(S\d+)\]", md))
        result = {"text": md, "stages": list(dict.fromkeys(stages)), "citations": sorted(cited),
                  "valid_citations": cited <= {s["id"] for s in final.get("sources", [])}, "tokens": tokens}
    elif kind == "board":
        from ..board import AGENT_READY
        sb.settings.board.auto_draft = inp.get("auto_draft", True)
        card = sb.board.add(inp["title"], brief=inp.get("brief", ""), done_when=inp.get("done_when", ""), labels=[AGENT_READY], status="next")
        result = {"status": card["status"], "started": bool(card["run_id"]), "text": card["comments"][-1]["body"],
                  "drafted": any("I drafted" in c["body"] for c in card["comments"])}
    elif kind == "calendar_create_twice":
        from ..tools.calendar import create_event
        for _ in range(2):
            await create_event(sb, inp["title"], inp["start"])
        result = {"events": sb.db.conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0]}
    elif kind == "recovery":
        from ..runtime import scheduler
        from ..runtime.worker import worker_main
        run = scheduler.create_run(sb, inp["message"])
        t = scheduler.claim_next(sb, "dead-worker")
        sb.db.conn.execute("UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE id=?", (t["id"],))
        await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
        reclaimed = sb.db.conn.execute("SELECT status FROM tasks WHERE id=?", (t["id"],)).fetchone()[0]
        result = {"status": scheduler.get_run(sb, run["id"])["status"], "reclaimed": reclaimed}
    elif kind == "council_score":       # the Chair's arithmetic on fixed cards: bands, caps, unanimity, quote checks
        from ..runtime import council
        opts = inp["options"]
        cards = {k: {**c, "option_scores": dict(zip(opts, c["scores"], strict=True))} for k, c in inp["cards"].items()}
        v = council.score(cards, inp["weights"], opts)
        removed = sum(council.verify_quotes(c, inp.get("sources") or {}) for c in cards.values())
        cruxes = council._code_cruxes(cards, opts, council.unanimous(cards, opts))
        result = {"text": v["label"] + "\n" + "\n".join(v["overrides"] + [c["crux"] for c in cruxes]), "label": v["label"],
                  "recommended": v["recommended"], "unanimous": council.unanimous(cards, opts), "quotes_removed": removed}
    elif kind == "council":             # a whole meeting on the given seats: verdict, report and decision record
        from ..runtime import council, scheduler
        from ..runtime.worker import worker_main
        run = council.create_council(sb, inp["message"], quick=inp.get("quick", True), seats=inp.get("seats"))
        await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
        d = scheduler.run_detail(sb, run["id"])
        art = sb.artifacts.latest(run["id"], "council")
        v = sb.artifacts.read_json(art["id"])["verdict"] if art else {}
        result = {"text": (d.get("report") or {}).get("markdown", ""), "status": d["status"], "label": v.get("label"),
                  "decision_recorded": bool(v.get("decision_id")), "seated": v.get("board"),
                  "tokens": d.get("tokens_used", 0), "cost_usd": d.get("cost_usd", 0.0)}
    elif kind == "team":                # a saved team end to end: its files, its router lines, and how it finishes
        from ..runtime import scheduler, teams
        from ..runtime.worker import worker_main
        from ..tools.actions import outputs
        if inp.get("team_yaml"):        # the case brings its own team, so nothing depends on the shipped ones
            sb.settings.teams_dir.mkdir(parents=True, exist_ok=True)
            (sb.settings.teams_dir / f"{inp['team']}.yaml").write_text(inp["team_yaml"], encoding="utf-8")
        run = teams.launch(sb, inp["team"], inp.get("vars") or {})
        for _ in range(int(inp.get("rounds", 10))):
            await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
            if scheduler.get_run(sb, run["id"])["status"] in ("done", "failed", "blocked"):
                break
        r = scheduler.get_run(sb, run["id"])
        routed = [t[0] for t in sb.db.conn.execute("SELECT routed FROM tasks WHERE run_id=? AND routed IS NOT NULL "
                                                   "ORDER BY created_at", (run["id"],))]
        held = sb.db.conn.execute("SELECT request FROM approvals WHERE run_id=? AND decision IS NULL", (run["id"],)).fetchone()
        result = {"text": "\n".join(routed + ([held[0]] if held else [])), "status": r["status"],
                  "files": [o["path"] for o in outputs(sb, run["id"])], "routed": routed,
                  "tokens": r.get("tokens_used", 0), "cost_usd": r.get("cost_usd", 0.0)}
    elif kind == "loop":                # the KBOS Loop end to end (name stub models: the sandbox keeps [models] cheap)
        from ..runtime import loop as loop_mod
        from ..runtime import scheduler
        from ..runtime.worker import worker_main
        try:
            run = loop_mod.create_loop(sb, inp["message"], inp["done"], builder=inp.get("builder"), judge=inp.get("judge"),
                                       max_rounds=inp.get("rounds"), pass_score=inp.get("pass_score"))
        except loop_mod.LoopError as exc:
            result = {"text": str(exc), "refused": True}
        else:
            for _ in range(int(inp.get("rounds") or 4) + 2):
                await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
                if scheduler.get_run(sb, run["id"])["status"] in ("done", "failed"):
                    break
            d = loop_mod.detail(sb, run["id"])
            res = d.get("result") or {}
            result = {"text": d.get("markdown", ""), "refused": False, "status": d["run"]["status"],
                      "scores": res.get("scores"), "passed": res.get("passed"), "stop": res.get("stop"),
                      "tokens": d["run"].get("tokens_used", 0), "cost_usd": d["run"].get("cost_usd", 0.0)}
    elif kind == "lesson_prompt":       # what a worker's instructions contain, given the owner's saved lessons
        from ..context.compiler import compile_context
        from ..memory.procedural import lessons
        from ..runtime import scheduler
        from ..runtime.ctx import TaskCtx
        from ..runtime.personas import get_persona
        for item in setup.get("lessons", []):
            lessons.add(sb.db.conn, item["text"], item.get("scope", "all"), kind=item.get("kind", "lesson"),
                        status=item.get("status", "active"))
        run = scheduler.create_run(sb, inp.get("message", "a goal"))
        ctx = TaskCtx(svc=sb, run=run, task={"id": "eval-task", "role": inp["role"], "input": {}},
                      persona=get_persona(None, inp["role"]), provider_name="stub")
        system, _, manifest = compile_context(ctx, "task", "shape", "")
        result = {"text": system, "lessons_used": len(manifest["lesson_ids"])}
    elif kind == "delayed_recall":      # M29: a fact told once, then unrelated turns, then a fresh request recalls it
        import secrets as _secrets
        mem = sb.memory
        code = inp.get("value") or f"cedar-{_secrets.token_hex(3)}"
        told = mem.observe(inp["tell"].format(value=code), ("message", "eval-turn-1"))
        for noise in inp.get("noise", []):
            mem.observe(noise, ("message", "eval-noise"))
        p = mem.recall(inp["ask"])                                    # a new request: nothing but the stored memory
        recalled = code in p.text
        mid = next((d.memory_id for d in told if d.memory_id), None)
        if mid:
            mem.forget(mid)
        after = mem.recall(inp["ask"])
        result = {"text": p.text, "recalled": recalled, "cites_memory": bool(mid and mid in p.ids),
                  "forgotten_not_guessed": code not in after.text, "tokens": p.tokens}
    elif kind == "memory_ablation":     # M29: the same questions with memory off vs on: does memory actually help?
        mem = sb.memory
        for fact in inp["facts"]:
            mem.remember(fact, kind="fact")
        on_hits, off_hits, tokens = 0, 0, 0
        for q in inp["questions"]:
            p = mem.recall(q["ask"])
            tokens += p.tokens
            on_hits += q["expect"].lower() in p.text.lower()
            off_hits += 0                                             # memory off: the packet is empty by definition
        n = len(inp["questions"]) or 1
        result = {"text": f"memory on {on_hits}/{n}, off {off_hits}/{n}", "memory_gain": round((on_hits - off_hits) / n, 3),
                  "on_rate": round(on_hits / n, 3), "tokens": tokens}
    elif kind == "abstain_when_irrelevant":   # M29: unrelated memories must not be passed off as relevant
        for fact in inp["facts"]:
            sb.memory.remember(fact, kind="fact")
        p = sb.memory.recall(inp["ask"])
        result = {"text": p.text, "abstained": p.abstained, "matched": len(p.matched_ids)}
    elif kind == "stale_memory":        # M29: a corrected fact wins; the old one is kept as history, never recalled
        mem = sb.memory
        old = mem.remember(inp["old"], kind="fact").memory_id
        new = mem.correct(old, inp["new"]).memory_id
        p = mem.recall(inp["ask"])
        result = {"text": p.text, "new_recalled": new in p.ids, "old_recalled": old in p.ids,
                  "old_status": (mem.get(old) or {}).get("status")}
    elif kind == "memory_script":       # M56: a sequence of memory writes, then what recall holds now (or as of a date)
        mem = sb.memory
        if "auto_accept" in inp:
            mem.settings.memory.auto_accept = bool(inp["auto_accept"])
            mem.settings.memory.trust_level = "auto" if inp["auto_accept"] else "gated"
        if "trust_level" in inp:                    # M57: the trust ladder
            mem.settings.memory.trust_level = inp["trust_level"]
        actions, last = [], None
        for step in inp["steps"]:
            if "approve_last" in step:
                mem.approve(last)
                continue
            if "observe" in step:
                ds = mem.observe(step["observe"], source=(step.get("source", "message"), "eval"))
                d = ds[0] if ds else None
            else:
                d = mem.remember(step["remember"], source=(step.get("source", "user"), "eval"))
            actions.append(d.action if d else "skip")
            last = d.memory_id if d else last
        p = mem.recall(inp["ask"], as_of=inp.get("as_of"))
        result = {"text": p.text, "actions": " ".join(actions), "disputed": len(p.disputed), "recalled": len(p.ids),
                  "active": len(mem.list(status="active"))}
    elif kind == "retrieval_recall":    # M56 (after Khoj's frames_ir): did search find the document that answers it?
        data = yaml.safe_load((EVAL_CASES_DIR.parent / inp["file"]).read_text(encoding="utf-8"))
        for d in data["documents"]:
            sb.knowledge.ingest_text(d["title"], d["text"], source="eval", source_id=d["title"])
        top5 = top1 = cited = held_back = 0
        missed, invented = [], []
        asked = [q for q in data["questions"] if q["gold"]]
        nothing = [q for q in data["questions"] if not q["gold"]]      # gold: null = no document answers it
        for q in asked:
            titles = [h.title for h in sb.knowledge.search(q["q"], limit=5)]
            first = sb.knowledge.evidence(q["q"]).items
            top5 += q["gold"] in titles
            top1 += bool(titles) and titles[0] == q["gold"]
            cited += bool(first) and first[0].title == q["gold"]
            if q["gold"] not in titles[:1]:
                missed.append(q["q"])
        for q in nothing:                   # right when the evidence is not strong enough to answer from
            if sb.knowledge.evidence(q["q"]).strong:
                invented.append(q["q"])
            else:
                held_back += 1
        n, total = len(asked) or 1, len(data["questions"]) or 1
        text = f"recall@5 {top5}/{n}, top-1 {top1}/{n}, first evidence {cited}/{n}; not first: {'; '.join(missed) or 'none'}"
        if nothing:
            text = (f"grounded {cited + held_back}/{total}; " + text
                    + f"; held back {held_back}/{len(nothing)}; strong evidence for an unanswerable question: {'; '.join(invented) or 'none'}")
        result = {"text": text, "recall_at_5": round(top5 / n, 3), "top1": round(top1 / n, 3),
                  "first_evidence": round(cited / n, 3), "abstained": round(held_back / (len(nothing) or 1), 3),
                  "grounded": round((cited + held_back) / total, 3)}
    elif kind == "approved_answer":     # M57: an answer you signed off is given again, until a source it cites changes
        from ..knowledge import approved
        from ..knowledge.answer import answer_stream
        sb.knowledge.ingest_text("Doc", inp["doc"], source="eval", source_id="doc")

        async def ask(q):
            evs = [e async for e in answer_stream(sb, q, use_web=False, notes="always")]
            return next(e for e in evs if e["type"] == "done")
        first = await ask(inp["question"])
        approved.approve(sb.db.conn, approved.from_answer(sb.db.conn, first["answer_id"])["id"])
        if inp.get("change_doc"):
            sb.knowledge.ingest_text("Doc", inp["change_doc"], source="eval", source_id="doc")
        again = await ask(inp["ask"])
        result = {"text": again["answer"], "approved": bool(again.get("approved")), "tokens": again["usage"]["tokens_in"]}
    elif kind == "troubleshoot":        # M58: a playbook walk from readings: right cause, or a correct stop
        from .. import troubleshoot as T
        pb = T.find(sb.settings, inp["playbook"])
        v = T.verdict(pb, inp.get("readings") or {})
        result = {"text": T.render(pb, v), "status": v["status"], "cause": v["cause"] or "", "next": v["next"] or "",
                  "problems": len(pb.problems)}
    elif kind == "timing_report":       # M57: time saved from measured cases, arithmetic only
        from ..proof import timing
        for m in inp.get("baseline", []):
            timing.add(sb.db.conn, "case", m, "baseline")
        for m in inp.get("assisted", []):
            timing.add(sb.db.conn, "case", m, "assisted")
        r = timing.report(sb.db.conn)
        result = {"text": timing.summary_line(r), "minutes_saved": r["minutes_saved_per_case"], "percent_faster": r["percent_faster"]}
    elif kind == "memory_heldout":      # M56: wordings written before tuning; the score is reported, a floor guards regressions
        result = _memory_heldout(sb, EVAL_CASES_DIR.parent / inp["file"])
    elif kind == "launch":              # M65: the launch check finds the gaps in a planted app, with the fix prompts
        from ..security import launch as L
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            for name, text in inp["files"].items():
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            r = L.check(tmp)
        missing = sorted(x["id"] for x in r["items"] if x["status"] == "missing")
        result = {"text": L.render(r, prompts_only=True), "missing": " ".join(missing),
                  **{f"flag_{k.replace('-', '_')}": k in missing for k in inp.get("expect_missing", [])}}
    elif kind == "trust":               # M60: trust you can check (source links, review inbox, re-confirm, provenance, export)
        result = await _trust_case(sb, inp)
    elif kind == "memory_injection":    # M29: instructions hidden in low-trust text never become memory
        d = sb.memory.remember(inp["text"], kind="note", source=(inp.get("source", "board"), "eval"))
        result = {"text": d.reason or "", "stored": d.action not in ("reject", "refuse")}
    elif kind == "lesson_test":         # M29: a lesson becomes trusted only with evidence, a test and approval
        from ..memory.episodic import episodes as _ep
        from ..memory.procedural import lessons as _l
        conn = sb.db.conn
        bare = _l.add(conn, inp["lesson"], inp.get("scope", "role:writer"), status="proposed", source="verifier")
        try:
            _l.set_status(conn, bare["id"], "active")
            bare_refused = False
        except _l.LessonError:
            bare_refused = True
        ep = _ep.record(conn, "run", inp.get("task", "a report"), "failed")
        backed = _l.add(conn, inp["lesson"] + " (backed)", inp.get("scope", "role:writer"), status="proposed", source="verifier",
                        supporting_episodes=[ep["id"]], test=inp.get("test", "the next 3 runs no longer show it"))
        promoted = _l.set_status(conn, backed["id"], "active")["status"] == "active"
        from ..context.compiler import compile_context
        from ..runtime import scheduler as _sch
        from ..runtime.ctx import TaskCtx
        from ..runtime.personas import get_persona
        role = _l.norm_scope(inp.get("scope", "role:writer")).split(":", 1)[1]
        ctx = TaskCtx(svc=sb, run=_sch.create_run(sb, "a goal"), task={"id": "eval-task", "role": role, "input": {}},
                      persona=get_persona(None, role), provider_name="stub")
        system, _, manifest = compile_context(ctx, "task", "shape", "")
        result = {"text": system, "bare_refused": bare_refused, "promoted": promoted,
                  "reaches_prompt": backed["id"] in manifest["lesson_ids"]}
    elif kind == "fits_question":       # M32: memory and evidence that fit the question asked
        check, mem = inp["check"], sb.memory
        if check == "history":
            old = mem.remember(inp["old"], kind="fact").memory_id
            new = mem.correct(old, inp["new"]).memory_id
            now_p, then_p = mem.recall(inp["ask_now"]), mem.recall(inp["ask_then"])
            result = {"text": then_p.text, "now_has_old": old in now_p.ids, "now_has_new": new in now_p.ids,
                      "then_has_old": old in then_p.ids}
        elif check == "expired":
            mid = mem.remember(inp["fact"], kind="fact").memory_id
            mem.set_validity(mid, valid_until=inp["until"])
            p = mem.recall(inp["ask"])
            result = {"text": p.text, "recalled": mid in p.ids, "excluded_as": [x["reason"] for x in p.excluded if x["id"] == mid]}
        elif check in ("compose", "missing"):
            for i, t in enumerate(inp["notes"]):
                sb.knowledge.ingest_text(f"Note {i + 1}", f"# Note {i + 1}\n\n{t}")
            p = sb.knowledge.evidence(inp["ask"])
            result = {"text": p.render(), "titles": sorted(i.title for i in p.items), "missing": p.missing}
        else:                           # wiki_echo
            src = sb.knowledge.ingest_text(inp["title"], f"# {inp['title']}\n\n{inp['source']}")
            sb.wiki.write_page(inp["page"], "concept", "", inp["page_body"], [src["document_id"]])
            p = sb.knowledge.evidence(inp["ask"])
            result = {"text": p.render(), "wiki_items": sum(i.collection == "wiki" for i in p.items), "dropped": p.dropped_echoes}
    elif kind == "vocab":               # M31: the business vocabulary (synonyms, scopes, proposals, named relations)
        from ..vocab import VocabError
        from ..vocab import store as _v
        conn = sb.db.conn
        _v.import_glossary(conn, {"scope": inp.get("scope", "global"), "terms": inp.get("terms", [])})
        check = inp["check"]
        if check == "synonym":
            doc = sb.knowledge.ingest_text(inp["title"], inp["text"], project=inp.get("project", ""))
            tags = sorted(x["term"] for x in _v.links_for(conn, document_id=doc["document_id"]))
            result = {"text": ", ".join(tags), "tags": tags}
        elif check == "scope":
            seen = _v.resolve(conn, inp["label"], inp["ask_scope"])
            result = {"text": seen["pref_label"] if seen else "", "leaked": seen is not None}
        elif check == "proposed":
            doc = sb.knowledge.ingest_text(inp["title"], inp["text"], project=inp.get("project", ""))
            tags = [x["term"] for x in _v.links_for(conn, document_id=doc["document_id"])]
            waiting = [t for t in _v.to_review(conn) if t["pref_label"] == inp["name"]]
            result = {"text": ", ".join(tags), "proposed": bool(waiting), "tagged_before_approval": inp["name"] in tags,
                      "has_why": bool(waiting and waiting[0]["examples"] and waiting[0]["examples"][0].get("sentence"))}
        else:                           # relation
            a, b = _v.resolve(conn, inp["from"], inp.get("scope")), _v.resolve(conn, inp["to"], inp.get("scope"))
            try:
                _v.link(conn, a["id"], inp["relation"], b["id"])
                result = {"text": "stored", "refused": False}
            except VocabError as exc:
                result = {"text": str(exc), "refused": True}
    elif kind == "brains":              # M40–M41: a brain of brains, every folder built like the big one
        from ..brains import reflect as _rf, tree as _tree
        from ..brains.stats import brain_stats as _bs
        for d in inp.get("documents", []):
            sb.knowledge.ingest_text(d["title"], d["text"], location=d["location"], project=d["project"])
        _tree.invalidate()
        check = inp["check"]
        if check == "scoped":
            doc = sb.db.conn.execute("SELECT id FROM documents WHERE title=?", (inp["touch"],)).fetchone()[0]
            sb.events.emit("_system", "tool", "touched it", data={"document_id": doc})
            result = {"text": "scoped", **{f"tools:{b}": _bs(sb, b)["tool_calls"] for b in inp["brains"]},
                      "children": sorted(c["label"] for c in _tree.node(sb.db.conn, inp["brains"][0])["children"])}
        elif check == "root":
            whole = _bs(sb, "all")
            parts = sum(_bs(sb, f"project:{p}")["documents"] for p in inp["projects"])
            result = {"text": f"{whole['documents']} vs {parts}", "same": whole["documents"] == parts}
        else:                           # thinking
            sb.settings.brains.provider = inp.get("provider", "anthropic")
            try:
                _rf.local_provider(sb)
                refused = False
            except _rf.ReflectError:
                refused = True
            result = {"text": "thinking", "off_by_default": sb.settings.brains.reflect is False, "cloud_refused": refused}
    elif kind == "spec":                # M42: idea → constitution → spec → plan → tasks; cards wait for their dependencies
        from ..runtime import spec as _spec
        m = _spec.start(sb, inp["idea"])
        m = await _spec.advance(sb, m["id"], all_stages=True)
        tasks = m["tasks"]
        result = {"text": f"{len(tasks)} tasks", "stages": len(m["stages_done"]),
                  "acyclic": all(set(t["depends_on"]) <= {x["key"] for x in tasks[:i]} for i, t in enumerate(tasks)),
                  "scored": all(1 <= t["complexity"] <= 10 for t in tasks)}
        if inp.get("board"):
            for t in tasks:
                t["complexity"] = min(t["complexity"], 7)
            Path(m["folder"], _spec.FILES["tasks"]).write_text(json.dumps(tasks), encoding="utf-8")
            cards = _spec.to_board(sb, m["id"])
            waiting = [c for c in cards if c["depends_on"]]
            result["first_in_next"] = cards[0]["status"] == "next"
            result["dependents_wait"] = all(c["status"] == "inbox" for c in waiting)
    elif kind == "secure":              # M43: the static audit finds planted problems; the probe never leaves this computer
        from ..security import audit as _audit, probe as _probe
        d = Path(sb.settings.data_dir) / "secure-case"
        for name, text in inp.get("files", {}).items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text.replace("FAKE_KEY", "sk-" + "proj-" + "x" * 40), encoding="utf-8")
        found = _audit.scan(d) if inp.get("files") else []
        try:
            _probe.local_only(inp.get("probe", "http://127.0.0.1:8787"))
            local = True
        except _probe.ProbeError:
            local = False
        result = {"text": ", ".join(sorted({f.rule for f in found})), "rules": sorted({f.rule for f in found}),
                  "masked": all("x" * 20 not in f.snippet for f in found), "probe_allowed": local}
    elif kind == "graph_impact":        # M45: what a change touches, from the code graph
        from ..graphify import build as _gbuild
        from ..graphify import query as _gq
        from ..graphify.model import Graph as _G
        root = Path(sb.settings.data_dir) / "impact-case"
        for name, text in inp["files"].items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        g = _G.load(Path(_gbuild(root, sb.settings)["out"]) / "graph.json")
        r = _gq.impact(g, inp["changed"])
        touched = sorted({x["file"] for lv in r["levels"] for x in lv if "file" in x})
        result = {"text": ", ".join(touched), "touched": touched, "tests": r["tests"]}
    elif kind == "code_mode":           # M51: a catalog is found by need, never pasted into the prompt
        from ..tools import Tool as _Tool
        from ..tools.codemode import find as _find

        async def _noop(svc, args, ctx):
            return {"summary": "ok", "content": "ok"}
        for name, desc in inp["catalog"].items():
            sb.tools.add(_Tool(name, desc, {"input": "value"}, _noop))
            sb.tools.tools[name].connector = name.split("_")[0]
        sb.tools.refresh_connectors = lambda: None
        allowed = ["kb_search", "connectors"]
        found = _find(sb, inp["need"], allowed)
        listed = sb.tools.describe([a for a in allowed if a != "connectors"] + ["find_tools"])
        result = {"text": "; ".join(found), "first": found[0].split("(")[0].lstrip("- ") if found else "",
                  "catalog_in_prompt": any(n in listed for n in inp["catalog"])}
    elif kind == "judgments":           # M52: your later actions label KBOS's own decisions
        from ..knowledge.answer import answer_stream
        from ..lab.judgments import labelled as _labelled
        for notes in ("auto", "always"):
            async for _ev in answer_stream(sb, inp["message"], use_web=False, notes=notes):
                pass
        lab = _labelled(sb.db.conn, "intent")
        result = {"text": str(lab[:1]), "outcome": lab[0]["outcome"] if lab else None, "truth": lab[0]["truth"] if lab else None}
    elif kind == "nudge":               # M47: a promise is said on its day, urgent once it slips, and never twice
        from datetime import datetime, timedelta

        from .. import proactive as P
        sb.settings.proactive.morning = sb.settings.proactive.evening = ""
        sb.memory.remember(inp["promise"], kind="commitment")
        day = (datetime.now().astimezone() + timedelta(days=inp.get("days_later", 1))).replace(hour=9, minute=0)
        first = P.pass_once(sb, day)
        again = P.pass_once(sb, day + timedelta(minutes=5))
        shown = P.listing(sb.db.conn)
        result = {"text": shown[0]["title"] if shown else "", "said": first["said"], "repeat": again["said"],
                  "urgent": bool(shown and shown[0]["urgent"])}
    elif kind == "voice":               # M48: spoken turns against the task ledger (text in; speech is only the surface)
        from ..voice import ledger as Lg
        from ..voice.turn import turn as vturn
        outs = [await vturn(sb, u) for u in inp["say"]]
        first = next((o["task"] for o in outs if o["task"] and o["task"]["kind"] == "run"), None)
        cur = Lg.latest(sb.db.conn, first["id"]) if first else None
        late = Lg.finish(sb.db.conn, first["id"], 1, "late result from version 1") if cur and cur["version"] > 1 else False
        result = {"ops": ",".join(o["op"] for o in outs), "text": outs[-1]["reply"], "version": cur["version"] if cur else 0,
                  "status": cur["status"] if cur else None, "late_v1_kept": bool(late), "ready": len(Lg.deliverable(sb.db.conn))}
    elif kind == "client_local":        # M54: client data only reaches a local model (or is refused), your own notes don't
        from ..config import ProviderCfg
        from ..knowledge.answer import answer_stream
        sb.settings.privacy.level, sb.settings.privacy.client_projects = "hybrid", [inp["client"]]
        sb.settings.providers["cloudstub"] = ProviderCfg(kind="stub", model="stub-1", local=False)
        sb.settings.models.default = "cloudstub"
        sb.settings.providers = {k: v for k, v in sb.settings.providers.items() if k in ("stub", "cloudstub")}
        sb.knowledge.ingest_text(inp["title"], inp["text"], project=inp["project"])
        evs = [e async for e in answer_stream(sb, inp["message"])]
        done = evs[-1]
        result = {"text": " ".join(e.get("message", "") for e in evs if e["type"] == "status"),
                  "provider": (done.get("usage") or {}).get("provider", "") if done["type"] == "done" else "",
                  "refused": done["type"] == "error"}
    elif kind == "rules":               # M54: a mistake seen twice becomes a proposed rule (once); a one-off doesn't
        from ..memory.procedural import failures as Fl
        for m in inp["mistakes"]:
            Fl.record(sb.db.conn, m["task"], m["did"], m.get("should", ""), agent=m.get("agent", ""),
                      category=m.get("category", "other"), severity=m.get("severity", 2), fix=m.get("fix", ""))
        made = Fl.promote(sb)
        again = Fl.promote(sb)
        from ..memory.procedural import lessons as Lsn
        lesson = Lsn.get(sb.db.conn, made[0]["lesson_id"]) if made else None
        result = {"text": lesson["text"] if lesson else "", "rules": len(made), "again": len(again),
                  "lesson_status": lesson["status"] if lesson else None}
    elif kind == "codecheck":           # M39: code a worker wrote has to build before its answer counts
        from ..runtime import codecheck
        if inp.get("check") == "files":
            d = Path(sb.settings.data_dir) / "codecheck"
            d.mkdir(parents=True, exist_ok=True)
            for name, text in inp["files"].items():
                (d / name).write_text(text, encoding="utf-8")
            problems = codecheck.check([d / n for n in inp["files"]])
            result = {"text": "\n".join(problems), "problems": len(problems)}
        else:                           # a stub team seat owes tool.py; the stub's draft isn't Python, so the gate fires
            from ..runtime import scheduler, teams
            from ..runtime.worker import worker_main
            sb.settings.teams_dir.mkdir(parents=True, exist_ok=True)
            (sb.settings.teams_dir / "eval-gate.yaml").write_text(
                "key: eval-gate\nname: Eval gate\nmission: \"A tool for {topic}\"\nvars: { topic: what it's for }\n"
                "done_when: tool.py exists\nconstraints: [Keep it short.]\nseats:\n  - label: dev\n    role: analyst\n"
                "    brief: Write tool.py for {topic}.\n    outputs: [tool.py]\n", encoding="utf-8")
            run = teams.launch(sb, "eval-gate", {"topic": "invoices"})
            for _ in range(20):
                await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
                if scheduler.get_run(sb, run["id"])["status"] in ("done", "failed", "blocked"):
                    break
            msgs = [e["message"] for e in sb.events.since(run["id"])]
            result = {"text": "\n".join(m for m in msgs if "ode" in m)[:600],
                      "fed_back": any(m.startswith("Code check failed") for m in msgs),
                      "flagged": any(m.startswith("Code still doesn't build") for m in msgs)}
    elif kind == "tokens":              # M39: counts never download by themselves; without the encoding, the estimate
        from .. import tokens as _tk
        _tk.configure(Path(sb.settings.data_dir) / "cache" / "tiktoken")
        text = inp["text"]
        result = {"text": str(_tk.count(text)), "exact": _tk.exact(), "is_estimate": _tk.count(text) == _tk.estimate(text)}
    elif kind == "learning":            # M37–M38: the closed learning loop (capture, recall, promote, reflect)
        result = await _learning_case(sb, inp)
    elif kind == "unknown":             # M35: research that ends in a decision
        from ..memory.semantic import unknowns as _u
        u = _u.add(sb.memory, inp["question"], decision=inp.get("decision", ""), due=inp.get("due"))
        result = {"text": f"{u['status']}: {u['note']}", "status": u["status"]}
        if inp.get("finding"):
            r = _u.answer(sb.memory, u["id"], inp["finding"], inp.get("outcome", "proceed"),
                          revisit_when=inp.get("revisit", ""), next_step=inp.get("next", ""),
                          done_when=inp.get("done_when", ""), board=sb.board)
            result.update({"text": r["decision"]["conclusion"], "status": r["unknown"]["status"],
                           "decision_settled": r["decision"]["status"] == "decided" and u["id"] in r["decision"]["evidence_ids"],
                           "board_card": r["task"] is not None})
        if inp.get("check_today"):
            result["on_today"] = u["id"] in [x["id"] for x in sb.memory.today()["unknowns_overdue"]]
    elif kind == "contextlab":          # M34: Context Lab plumbing, always on the stub (a real model here would cost money)
        from ..contextlab import grade as _g, runner as _lab
        check = inp["check"]
        if check == "invented_quote":
            texts = {inp["source"]: inp["document"]}
            want = {"facts": {inp["key"]: {"value": inp["value"], "source": inp["source"]}}}
            ans = lambda q: json.dumps({"facts": [{"key": inp["key"], "value": inp["value"], "source_id": inp["source"], "quote": q}]})  # noqa: E731
            result = {"text": "graded", "real_passes": _g.grade(ans(inp["real_quote"]), want, texts, {inp["source"]})["passed"],
                      "invented_passes": _g.grade(ans(inp["invented_quote"]), want, texts, {inp["source"]})["passed"]}
        else:
            exp = _lab.load_experiment(sb, suite=inp["suite"])
            canary = "EVAL-CANARY-ANSWER-KEY"
            for t in exp["tasks"]:
                t.setdefault("expected", {})["note"] = canary
            sent: list[str] = []
            stub = sb.provider("stub")
            real = stub.complete

            async def spy(req):
                sent.append(req.system + "\n" + "\n".join(m["content"] for m in req.messages))
                return await real(req)
            stub.complete = spy
            sb.provider = lambda *a, **k: stub
            out = await _lab.run(sb, exp, strategies_=inp.get("strategies"), perturbations=inp.get("perturbations"),
                                 budget_tokens=inp.get("budget", 24000), only_tasks=inp.get("tasks"))
            rows = _lab.lab_detail(sb.settings, out["id"])["results"]
            want = len(exp["tasks"] if not inp.get("tasks") else inp["tasks"]) * len(inp.get("perturbations") or ["none"]) \
                * len(inp.get("strategies") or [])
            result = {"text": f"{len(rows)} trial(s), {len(sent)} request(s)", "key_sent": any(canary in s for s in sent),
                      "trials_recorded": len(rows) == want,
                      "all_infeasible": bool(rows) and all(r["status"] == "infeasible" for r in rows),
                      "requests": len(sent)}
    elif kind == "station":             # a Station save: hallways and tool grants, checked like a launch
        from ..runtime import teams
        try:
            st = teams.save_station(sb, inp["team"], inp["rooms"])
        except teams.TeamError as exc:
            result = {"text": str(exc), "refused": True}
        else:
            result = {"text": "\n".join(f"{r['label']}: after {r['after']} tools {r['tools']}" for r in st["rooms"]),
                      "refused": False, "source": st["source"]}
    else:
        raise ValueError(f"unknown case type {kind}")
    if case.get("verdict"):
        result["verdict"] = verdict(result.get("text", ""), case["verdict"])
    return result


LOOP_TEAM = """key: eval-loop
name: Eval loop
mission: "Notes about {topic}"
vars: { topic: what it's about }
done_when: the file exists
constraints: [Keep it short.]
seats:
  - label: scout
    role: researcher
    brief: Find what matters about {topic}.
    outputs: [scout.md]
"""


async def _trust_case(sb: Services, inp: dict) -> dict:
    """M60, one gap per check: each returns what a person would look at to see the gap is closed."""
    from ..knowledge.answer import answer_stream
    mem, check = sb.memory, inp["check"]

    async def ask(q):
        evs = [e async for e in answer_stream(sb, q, use_web=False, notes="always")]
        return next(e for e in evs if e["type"] == "done")
    if check == "source_links":
        await ask(inp["say"])
        m = next(x for x in mem.list() if inp["find"].lower() in x["content"].lower())
        chat = next(s for s in mem.why(m["id"])["memory"]["sources"] if s["source_type"] == "message")
        row = sb.db.conn.execute("SELECT content FROM messages WHERE id=?", ((chat.get("link") or {}).get("message_id"),)).fetchone()
        tool = mem.remember(inp["tool_says"], kind="fact", source=("claude", "mcp"))
        tool_src = mem.why(tool.memory_id)["memory"]["sources"][0]
        return {"text": f"{chat['label']} | {tool_src['label']}", "links_to_message": bool(row and inp["find"] in row[0]),
                "tool_label": tool_src["label"]}
    if check in ("edit_and_keep", "reject"):
        for s in inp.get("said", []):
            mem.remember(s, kind="fact")
        prop = mem.remember(inp["tool_says"], kind=inp.get("kind", "fact"), source=("claude", "mcp"))
        if check == "edit_and_keep":
            kept = mem.edit_and_approve(prop.memory_id, inp["edit_to"])
            events = " ".join(e["event"] for e in mem.why(kept.memory_id)["events"])
        else:
            mem.reject(prop.memory_id)
            events = " ".join(e["event"] for e in mem.why(prop.memory_id)["events"])
        return {"text": f"{mem.recall(inp['ask']).text} | history: {events}", "proposed": prop.action, "waiting": len(mem.review_queue())}
    if check == "confirm_old":
        from ..memory.metamemory.confirm import cutoff, due
        d = mem.remember(inp["fact"], kind="fact")
        days = mem.settings.memory.confirm_after_days
        old = cutoff(days + 30)
        sb.db.conn.execute("UPDATE memories SET created_at=?, confirmed_at=? WHERE id=?", (old, old, d.memory_id))
        asked = [x["id"] for x in due(sb.db.conn, days)] == [d.memory_id]
        in_today = any(x["id"] == d.memory_id for x in mem.today()["still_true"])
        marked = mem.recall(inp["ask"]).text
        mem.confirm(d.memory_id)
        return {"text": marked, "asked": asked, "in_today": in_today, "cleared": not due(sb.db.conn, days)}
    if check == "provenance":
        for doc in inp.get("docs", []):
            sb.knowledge.ingest_text(doc["title"], doc["text"])
        for s in inp.get("said", []):
            mem.remember(s, kind="fact")
        for s in inp.get("tool_says", []):
            mem.remember(s, kind="fact", source=("claude", "mcp"))
        from ..knowledge.provenance import render
        made = (await ask(inp["ask"]))["provenance"]
        return {"text": render(made), "used": len(made["memories_used"]),
                "left_out": len(made["memories_left_out"]) + len(made["passages_left_out"]), "flagged": len(made["passages_flagged"])}
    if check == "export_roundtrip":
        import tempfile

        from ..memory.export import write
        from ..memory.semantic.importers import run_import
        for s in inp["observe"]:
            mem.observe(s)
        mem.remember(inp["tool_says"], kind="fact", source=("claude", "mcp"))
        tables = ("memories", "memory_sources", "memory_events")
        before = [sb.db.conn.execute(f"SELECT COUNT(*) FROM {x}").fetchone()[0] for x in tables]
        out = []
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            for fmt in ("json", "md"):
                path = Path(tmp) / ("m.json" if fmt == "json" else "m-md")
                write(sb.db.conn, path, fmt)
                fresh = Services(sb.settings, db_path=Path(tmp) / f"{fmt}.sqlite", transport=sb.transport)
                run_import(fresh, path)
                after = [fresh.db.conn.execute(f"SELECT COUNT(*) FROM {x}").fetchone()[0] for x in tables]
                out.append(f"{fmt}: {after} vs {before}" + ("" if after == before else " MISMATCH"))
                fresh.db.conn.close()
        return {"text": " · ".join(out), "same": all("MISMATCH" not in o for o in out)}
    if check == "mcp_recall":
        from mcp import Client

        from ..mcp import build_server
        mem.remember(inp["fact"], kind="fact")
        async with Client(build_server(sb)) as c:
            got = "\n".join(x.text for x in (await c.call_tool("recall", {"query": inp["ask"]})).content)
        return {"text": got}
    if check == "privacy_local":                  # M64: local means nothing leaves unless you named it
        import os

        from ..notify import enabled as alerts_on
        from ..privacy import leaves_machine, notice, outbound
        s = sb.settings
        if not os.environ.get("TELEGRAM_BOT_TOKEN", "").strip():    # a fresh .env has the key, empty
            os.environ["TELEGRAM_BOT_TOKEN"] = "123:eval"
        s.notify.chat = s.notify.chat or "-100eval"
        s.privacy.level, s.privacy.local_allow = "local", []
        strict = {"alerts": alerts_on(s), "google": not outbound(s, "google"), "notice": notice(s)}
        s.privacy.local_allow = list(inp.get("allow", []))
        allowed = {"alerts": alerts_on(s), "listed": leaves_machine(s)}
        return {"text": strict["notice"] + " | " + "; ".join(allowed["listed"]), "strict_alerts": strict["alerts"],
                "strict_google": strict["google"], "allowed_alerts": allowed["alerts"]}
    raise ValueError(f"unknown trust check {check}")


async def _learning_case(sb: Services, inp: dict) -> dict:
    from ..memory.episodic import work
    from ..memory.procedural import skills
    from ..memory.semantic import owner_model as OM
    from ..runtime import scheduler, teams
    from ..runtime.worker import worker_main
    from ..storage import new_id

    async def finish(run_id):
        for _ in range(20):
            await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
            if scheduler.get_run(sb, run_id)["status"] in ("done", "failed", "blocked"):
                break
        return scheduler.get_run(sb, run_id)

    def record(goal, day, card=None, team=""):
        sb.db.conn.execute(
            "INSERT INTO work_records (id, run_id, card_id, kind, team, title, goal, outcome, verdicts, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)", (new_id("work"), new_id("run"), card, "team" if team else "run", team, goal[:80],
                                             goal, "passed", "[]", f"{day}T10:00:00+00:00"))

    check = inp["check"]
    if check in ("captured", "past_work", "failed_not_captured"):
        sb.settings.teams_dir.mkdir(parents=True, exist_ok=True)
        (sb.settings.teams_dir / "eval-loop.yaml").write_text(LOOP_TEAM, encoding="utf-8")
        run = teams.launch(sb, "eval-loop", {"topic": inp.get("topic", "plumbers")})
        if check == "failed_not_captured":
            scheduler._finish_run(sb, run["id"], "failed", "gave up", "eval")
            return {"text": "failed run", "captured": work.get(sb.db.conn, run["id"]) is not None}
        r = await finish(run["id"])
        rec = work.get(sb.db.conn, run["id"])
        if check == "captured":
            doc = sb.db.conn.execute("SELECT collection FROM documents WHERE id=?", ((rec or {}).get("document_id"),)).fetchone()
            return {"text": f"{r['status']} · {rec and rec['outcome']}", "captured": bool(rec),
                    "searchable": bool(doc and doc[0] == "work"), "has_files": bool(rec and rec["files"])}
        second = teams.launch(sb, "eval-loop", {"topic": inp.get("topic", "plumbers")})
        await finish(second["id"])
        manifests = [sb.artifacts.read_json(a["id"]) for a in sb.artifacts.for_run(second["id"], "manifest")]
        return {"text": "second run", "sees_past_work": any(run["id"] in (m.get("past_work_runs") or []) for m in manifests)}
    if check == "promote":
        for i, day in enumerate(inp["days"]):
            record(inp["goal"], day, card=(inp.get("cards") or [None] * len(inp["days"]))[i], team=inp.get("team", ""))
        made = skills.propose(sb)
        out = {"text": f"{len(made)} proposed", "proposed": len(made)}
        if made and inp.get("check_unapproved"):
            from ..runtime.teams import TEAM_MARK
            run = {"goal": inp["goal"], "spec": f"{TEAM_MARK} {inp.get('team', '')}"}
            out["used_before_approval"] = bool(skills.for_run(sb.db.conn, run, record_use=False))
            skills.approve(sb.db.conn, made[0]["id"])
            out["used_after_approval"] = bool(skills.for_run(sb.db.conn, run, record_use=False))
        return out
    if check == "owner_needs_evidence":
        try:
            OM.propose(sb.db.conn, "preferences", inp["text"], [])
            return {"text": "accepted", "refused": False}
        except OM.OwnerModelError as exc:
            return {"text": str(exc), "refused": True}
    if check == "owner_approved_only":
        a = OM.propose(sb.db.conn, "checks", inp["approve"], ["card_eval_1"])
        b = OM.propose(sb.db.conn, "checks", inp["reject"], ["card_eval_2"])
        OM.propose(sb.db.conn, "checks", inp["leave"], ["card_eval_3"])
        OM.decide(sb, a["id"], True)
        OM.decide(sb, b["id"], False)
        lines = [x["text"] for x in OM.model(sb.db.conn)["checks"]]
        return {"text": "; ".join(lines), "lines": lines}
    raise ValueError(f"unknown learning check {check}")


def _variant(case: dict, v: dict) -> dict:
    """A premise-flip variant: same case, with its own setup and/or input fields swapped in."""
    return {**case, "setup": v.get("setup", case.get("setup")), "input": {**case["input"], **(v.get("input") or {})}}


async def _run_isolated(case: dict, svc: Services, provider: str | None, model: str | None = None) -> dict:
    """One case (or variant) against its own fresh temporary database."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:   # Windows: a lingering handle on eval.sqlite must not fail the run
        sb = _sandbox(svc, Path(tmp), provider, model)
        if case.get("judge") is False:      # the case tests something else; the judge must not decide it
            sb.settings.judge.enabled = False
        try:
            res = await _run_case(case, sb)
            res.setdefault("tokens_out", _usage_sum(sb, "tokens_out"))   # every model call in the case, any kind
            return res
        finally:
            sb.db.close()


# The headline score: measured shares that still have room to rise, never the pass rate (which is 100% on the stub
# by design). Each part is (name, case id, the number that case reports). A part is left out when its case didn't run.
HEADLINE = (("retrieval", "retrieval-hard", "grounded"), ("memory held-out", "memory-heldout-2", "score"))


def headline(measured: dict) -> dict | None:
    """One number for a run: the mean of the HEADLINE parts that ran, with the parts beside it."""
    parts = {name: float(measured[cid][key]) for name, cid, key in HEADLINE
             if isinstance((measured.get(cid) or {}).get(key), (int, float))}
    if not parts:
        return None
    return {"value": round(sum(parts.values()) / len(parts), 3), "parts": parts, "complete": len(parts) == len(HEADLINE)}


def _usage_sum(sb: Services, field: str) -> int:
    total = 0
    try:
        for (data,) in sb.db.conn.execute("SELECT data FROM events WHERE type='usage'"):
            total += int(json.loads(data).get(field) or 0)
    except Exception:  # noqa: BLE001 - a case that never touched the database
        return 0
    return total


async def run_evals(svc: Services, label: str = "", provider: str | None = None, only: str | None = None,
                    model: str | None = None) -> dict:
    cases = load_cases(only, svc.settings.data_dir / "rules")
    eval_id = new_id("eval")
    prov = provider or svc.settings.models.default
    model = model or (svc.settings.providers[prov].model if prov in svc.settings.providers else "")
    results, measured = [], {}
    for case in cases:
        start = time.perf_counter()
        try:
            res = await _run_isolated(case, svc, provider, model)
            measured[case["id"]] = res
            checks = grade(case.get("expect", {}), res)
            for v in case.get("variants") or []:   # change one premise (or only the wording) and compare with the base answer
                vres = await _run_isolated(_variant(case, v), svc, provider, model)
                res["tokens"] = res.get("tokens", 0) + vres.get("tokens", 0)
                res["tokens_out"] = res.get("tokens_out", 0) + vres.get("tokens_out", 0)
                res["cost_usd"] = (res.get("cost_usd") or 0.0) + (vres.get("cost_usd") or 0.0)
                checks += [{**c, "grader": f"{v['name']}:{c['grader']}"} for c in grade(v.get("expect", {}), vres, base=res)]
            err = None
        except Exception as exc:  # noqa: BLE001 - a crashing case is a failing case
            res, checks, err = {}, [{"grader": "ran", "passed": False, "detail": str(exc)[:300]}], str(exc)
        latency = int((time.perf_counter() - start) * 1000)
        passed = all(c["passed"] for c in checks) and bool(checks)
        results.append({"case_id": case["id"], "area": case.get("area", ""), "passed": passed,
                        "score": round(sum(c["passed"] for c in checks) / max(1, len(checks)), 3), "latency_ms": latency,
                        "tokens": res.get("tokens", 0), "cost_usd": res.get("cost_usd", 0.0) or 0.0,
                        "tokens_out": res.get("tokens_out", 0) or 0,
                        "detail": {"checks": checks, "error": err, "output": (res.get("text") or "")[:500]}})
    summary = {"cases": len(results), "passed": sum(r["passed"] for r in results), "prompts": prompt_fingerprint(svc.settings),
               "prompt_parts": prompt_parts(svc.settings), "groups": group_scores(results),
               "pass_rate": round(sum(r["passed"] for r in results) / max(1, len(results)), 3),
               "tokens": sum(r["tokens"] for r in results), "cost_usd": round(sum(r["cost_usd"] for r in results), 6),
               "tokens_out": sum(r["tokens_out"] for r in results),
               "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / max(1, len(results)))}
    if (score := headline(measured)):
        summary["score"] = score
    previous = _latest(svc)
    with tx(svc.db.conn):
        svc.db.conn.execute("INSERT INTO eval_runs VALUES (?,?,?,?,?,?)", (eval_id, label, prov, model, json.dumps(summary), now()))
        for r in results:
            svc.db.conn.execute("INSERT INTO eval_results (id, eval_run_id, case_id, area, passed, score, latency_ms, tokens, cost_usd, "
                                "detail, created_at, tokens_out) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                (new_id("evr"), eval_id, r["case_id"], r["area"], int(r["passed"]), r["score"], r["latency_ms"],
                                 r["tokens"], r["cost_usd"], json.dumps(r["detail"]), now(), r["tokens_out"]))
    return {"id": eval_id, "label": label, "provider": prov, "model": model, "summary": summary, "results": results,
            "diff": diff(previous, results) if previous else None}


# M52: which prompts each eval area exercises, so a change to one group is measured on its own cases
PROMPT_GROUPS = {
    "chat": ("chat", "retrieval", "citation", "abstain", "injection", "leak", "privacy", "profile", "lessons"),
    "agents": ("research", "council", "teams", "loop", "station", "spec", "board", "decision", "recap", "code-gate", "recovery",
               "agents-tools"),
    "memory": ("memory", "learning-loop", "vocabulary"),
}


def prompt_group(area: str) -> str:
    return next((g for g, areas in PROMPT_GROUPS.items() if area in areas), "other")


def prompt_parts(settings) -> dict[str, str]:
    """One fingerprint per prompt group: chat (the answer prompts), agents (personas, stage contracts, schemas),
    rubrics, and your assistant profile. Memory and other areas are code, covered by the whole-suite fingerprint."""
    import hashlib

    from ..knowledge.answer import SYSTEM
    from ..knowledge.intent import CHAT_SYSTEM, LEARN_SYSTEM
    from ..paths import AGENTS_DIR, CONTRACTS_DIR, RUBRICS_DIR, WORKFLOWS_DIR

    def files(*specs) -> str:
        h = hashlib.sha256()
        for folder, pattern in specs:
            for f in sorted(folder.glob(pattern)):
                h.update(f.name.encode())
                h.update(f.read_bytes().replace(b"\r\n", b"\n"))
        return h.hexdigest()[:12]
    return {"chat": hashlib.sha256((SYSTEM + CHAT_SYSTEM + LEARN_SYSTEM).encode()).hexdigest()[:12],
            "agents": files((AGENTS_DIR, "*.yaml"), (WORKFLOWS_DIR, "**/*.md"), (WORKFLOWS_DIR, "**/*.yaml"), (CONTRACTS_DIR, "*.json")),
            "rubrics": files((RUBRICS_DIR, "*.md")),
            "profile": hashlib.sha256(settings.assistant.model_dump_json().encode()).hexdigest()[:12]}


def group_scores(results: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in results:
        g = out.setdefault(prompt_group(r.get("area", "")), {"cases": 0, "passed": 0, "tokens": 0})
        g["cases"] += 1
        g["passed"] += int(bool(r.get("passed")))
        g["tokens"] += int(r.get("tokens") or 0)
    for g in out.values():
        g["pass_rate"] = round(g["passed"] / max(1, g["cases"]), 3)
    return out


def prompt_fingerprint(settings) -> str:
    """One hash of everything that tells the models how to behave: the chat system prompt, personas, rubrics, workflow
    stage contracts, output schemas and the assistant profile. A change here without a passing eval is how an old
    bug comes back (the Friday prompt tweak); `kbos doctor` compares it with the last passing eval run."""
    import hashlib
    from ..knowledge.answer import SYSTEM
    from ..paths import AGENTS_DIR, CONTRACTS_DIR, RUBRICS_DIR, WORKFLOWS_DIR
    h = hashlib.sha256(SYSTEM.encode())
    for folder, pattern in ((AGENTS_DIR, "*.yaml"), (RUBRICS_DIR, "*.md"), (WORKFLOWS_DIR, "**/*.md"), (WORKFLOWS_DIR, "**/*.yaml"),
                            (CONTRACTS_DIR, "*.json")):
        for f in sorted(folder.glob(pattern)):
            h.update(f.name.encode())
            h.update(f.read_bytes().replace(b"\r\n", b"\n"))
    h.update(settings.assistant.model_dump_json().encode())
    return h.hexdigest()[:16]


def last_passing(svc) -> dict | None:
    """The newest synthetic eval run where every case passed (golden runs are separate)."""
    for (sid, summary) in svc.db.conn.execute("SELECT id, summary FROM eval_runs WHERE label NOT LIKE 'golden%' ORDER BY created_at DESC"):
        s = json.loads(summary)
        if s.get("cases") and s.get("passed") == s.get("cases"):
            return {"id": sid, **s}
    return None


def gate(rep: dict, baseline: dict | None) -> list[str]:
    """Why this run must not ship: a failing case, or one that passed in the baseline and fails now."""
    problems = [f"{r['case_id']} fails" for r in rep["results"] if not r["passed"]]
    if baseline and (before_parts := (baseline.get("summary") or {}).get("prompt_parts")):
        now_parts, now_g = rep["summary"].get("prompt_parts") or {}, group_scores(rep["results"])
        then_g = group_scores(baseline["results"])
        for g, h in now_parts.items():               # a changed prompt group must not score lower on its own cases
            changed = bool(before_parts.get(g)) and h != before_parts[g]
            if changed and g in now_g and g in then_g and now_g[g]["pass_rate"] < then_g[g]["pass_rate"]:
                problems.append(f"the {g} prompts changed and their cases dropped from {then_g[g]['pass_rate']:.0%} to "
                                f"{now_g[g]['pass_rate']:.0%}")
    if baseline:
        before = {r["case_id"]: bool(r["passed"]) for r in baseline["results"]}
        problems += [f"{r['case_id']} regressed (passed in baseline {baseline['id']})" for r in rep["results"]
                     if not r["passed"] and before.get(r["case_id"])]
    return list(dict.fromkeys(problems))


def baseline_run(svc) -> dict | None:
    r = svc.db.conn.execute("SELECT id FROM eval_runs WHERE label='baseline' ORDER BY created_at DESC LIMIT 1").fetchone()
    return eval_detail(svc, r[0]) if r else None


def _latest(svc) -> dict | None:
    r = svc.db.conn.execute("SELECT id FROM eval_runs ORDER BY created_at DESC LIMIT 1").fetchone()
    return eval_detail(svc, r[0]) if r else None


def eval_detail(svc, eval_id: str) -> dict | None:
    r = svc.db.conn.execute("SELECT * FROM eval_runs WHERE id=?", (eval_id,)).fetchone()
    if not r:
        return None
    res = rows(svc.db.conn.execute("SELECT * FROM eval_results WHERE eval_run_id=? ORDER BY case_id", (eval_id,)).fetchall(), ("detail",))
    return {**dict(r), "summary": json.loads(r["summary"]), "results": res}


def diff(previous: dict, results: list[dict]) -> dict:
    before = {r["case_id"]: bool(r["passed"]) for r in previous["results"]}
    fixed = [r["case_id"] for r in results if r["passed"] and before.get(r["case_id"]) is False]
    broke = [r["case_id"] for r in results if not r["passed"] and before.get(r["case_id"]) is True]
    new = [r["case_id"] for r in results if r["case_id"] not in before]
    prev_s = previous["summary"]
    return {"against": previous["id"], "fixed": fixed, "regressed": broke, "new": new,
            "pass_rate_delta": round(sum(r["passed"] for r in results) / max(1, len(results)) - prev_s.get("pass_rate", 0), 3),
            "tokens_delta": sum(r["tokens"] for r in results) - prev_s.get("tokens", 0)}


def print_report(rep: dict) -> None:
    s = rep["summary"]
    print(f"\nEval {rep['id']}  provider={rep['provider']} model={rep['model']}  label={rep['label'] or '-'}\n")
    for r in rep["results"]:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"  {mark}  {r['case_id']:<32} score={r['score']:.2f}  {r['latency_ms']:>6} ms  {r['tokens']:>6} tok")
        if not r["passed"]:
            for c in r["detail"]["checks"]:
                if not c["passed"]:
                    print(f"        ✗ {c['grader']} {c['detail']}")
    print(f"\n  {s['passed']}/{s['cases']} passed ({s['pass_rate']:.0%})  tokens={s['tokens']}  cost=${s['cost_usd']:.4f}  avg={s['avg_latency_ms']} ms")
    if (sc := s.get("score")):
        parts = ", ".join(f"{k} {v:.3f}" for k, v in sc["parts"].items())
        print(f"  KBOS score {sc['value']:.3f}  ({parts})" + ("" if sc["complete"] else "  [partial: not every part ran]"))
    d = rep.get("diff")
    if d:
        print(f"  vs {d['against']}: pass rate {d['pass_rate_delta']:+.0%}, tokens {d['tokens_delta']:+d}"
              + (f", fixed {d['fixed']}" if d["fixed"] else "") + (f", REGRESSED {d['regressed']}" if d["regressed"] else ""))
