"""Runs and tasks: create, plan, claim (leases), execute, advance, answer, cancel, retry.

Python owns sequencing (ADR 0001). A task is runnable only when every dependency is `done` and its output committed.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from ..storage import new_id, now, row, rows, tx
from .ctx import NeedsInput, TaskCtx
from .personas import get_persona
from .roles import ROLE_FN, merge_evidence
from .schemas import parse_spec

log = logging.getLogger("kbos.scheduler")
TERMINAL = ("done", "failed", "canceled")
MAX_ATTEMPTS = 3
APPROVE_WORDS = {"approve", "approved", "yes", "y", "ok", "go", "lgtm", "accept"}
REJECT_WORDS = {"no", "n", "reject", "rejected", "nope", "stop"}
REVISE_TOKENS = 30000   # minimum fresh budget for a feedback rewrite + re-verify
_PAUSED: dict = {}      # the last daily-cap reason announced (so the pause is logged once, not every poll)


def _ts(seconds: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


# ---------------- runs ----------------

def create_run(svc, goal: str, spec: str | None = None, persona: str = "researcher", provider: str | None = None,
               approved: bool = False, budget_tokens: int | None = None, model: str | None = None) -> dict:
    s = svc.settings
    run_id, ts = new_id("run"), now()
    with tx(svc.db.conn):
        svc.db.conn.execute(
            """INSERT INTO runs (id, kind, goal, spec, status, stage, persona, provider, model, budget_tokens, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, "research", goal, spec or "", "queued", "planning", persona or "researcher", provider or "",
             model or (s.providers.get(provider or s.models.default).model if (provider or s.models.default) in s.providers else ""),
             budget_tokens or s.runtime.default_budget_tokens, ts, ts))
    svc.events.emit(run_id, "status", f"Run created: {goal[:120]}", stage="planning", data={"status": "queued"})
    if spec and approved:
        plan_tasks(svc, run_id, spec)
    else:
        _add_task(svc, run_id, "director", "Draft the spec", {"goal": goal})
    return get_run(svc, run_id)


def get_run(svc, run_id: str) -> dict | None:
    return row(svc.db.conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())


def list_runs(svc, limit: int = 30) -> list[dict]:
    return rows(svc.db.conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall())


def run_detail(svc, run_id: str) -> dict | None:
    run = get_run(svc, run_id)
    if not run:
        return None
    run["tasks"] = rows(svc.db.conn.execute(
        "SELECT * FROM tasks WHERE run_id=? ORDER BY created_at", (run_id,)).fetchall(), ("input", "depends_on"))
    for t in run["tasks"]:
        t["input"] = {k: v for k, v in (t["input"] or {}).items() if k in ("question", "goal", "feedback")}  # keep payload small
    run["artifacts"] = svc.artifacts.for_run(run_id)
    run["approvals"] = rows(svc.db.conn.execute("SELECT * FROM approvals WHERE run_id=? ORDER BY created_at", (run_id,)).fetchall(), ("request",))
    report = svc.artifacts.latest(run_id, "report")
    run["report"] = svc.artifacts.read_json(report["id"]) if report else None
    return run


def _add_task(svc, run_id: str, role: str, title: str, inp: dict, depends_on: list[str] | None = None) -> str:
    tid, ts = new_id("task"), now()
    svc.db.conn.execute(
        "INSERT INTO tasks (id, run_id, role, title, input, depends_on, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (tid, run_id, role, title, json.dumps(inp), json.dumps(depends_on or []), "queued", ts, ts))
    return tid


def plan_tasks(svc, run_id: str, spec_md: str) -> None:
    """Approved spec → its crew (a small DAG of researcher/coder/analyst workers, parallel where they don't depend on each
    other) or one researcher per question → the writer (editor) merges everything → verifier."""
    spec = parse_spec(spec_md)
    crew = (spec.get("crew") or [])[: svc.settings.runtime.max_workers]
    with tx(svc.db.conn):
        svc.db.conn.execute("UPDATE runs SET spec=?, stage='researching', status='queued', updated_at=? WHERE id=?", (spec_md, now(), run_id))
        if crew:
            by_label: dict[str, str] = {}
            for w in crew:
                deps = [by_label[a] for a in w.get("after", []) if a in by_label]
                by_label[w["label"]] = _add_task(svc, run_id, w["role"], f"{w['role'].capitalize()} · {w['label']}",
                                                 {"question": w["brief"], "label": w["label"]}, deps)
            workers = list(by_label.values())
        else:
            workers = [_add_task(svc, run_id, "researcher", f"Research: {q[:80]}", {"question": q}) for q in spec["questions"][:4]]
        writer = _add_task(svc, run_id, "writer", "Write the report", {}, workers)
        _add_task(svc, run_id, "verifier", "Verify the report", {}, [writer])
    svc.events.emit(run_id, "stage", f"Spec approved — {len(workers)} worker task(s) queued"
                    + (f" ({', '.join(sorted({w['role'] for w in crew}))})" if crew else ""), stage="researching",
                    data={"questions": spec["questions"], "crew": crew})


def refresh_run(svc, run_id: str) -> dict:
    run = get_run(svc, run_id)
    if run is None or run["status"] in TERMINAL:
        return run
    conn = svc.db.conn
    pending = conn.execute("SELECT kind FROM approvals WHERE run_id=? AND decision IS NULL", (run_id,)).fetchone()
    tasks = rows(conn.execute("SELECT role, status FROM tasks WHERE run_id=? ORDER BY created_at", (run_id,)).fetchall())
    statuses = {t["status"] for t in tasks}
    if pending:
        status = "blocked" if pending["kind"] == "accept_report" else "awaiting_input"
    elif "awaiting_input" in statuses:
        status = "awaiting_input"
    elif "failed" in statuses:
        status = "failed"
    elif "running" in statuses:
        status = "running"
    elif "queued" in statuses:
        status = "queued" if not any(t["status"] == "done" for t in tasks) else "running"
    else:
        status = run["status"]
    active = next((t for t in tasks if t["status"] in ("running", "awaiting_input", "queued")), None)
    stage = {"director": "planning", "researcher": "researching", "coder": "researching", "analyst": "researching",
             "writer": "writing", "verifier": "verifying"}.get(
        active["role"], run["stage"]) if active else run["stage"]
    if status != run["status"] or stage != run["stage"]:
        conn.execute("UPDATE runs SET status=?, stage=?, updated_at=? WHERE id=?", (status, stage, now(), run_id))
        svc.events.emit(run_id, "status", f"Run is {status.replace('_', ' ')}", stage=stage, data={"status": status})
        if status != run["status"]:
            _board_sync(svc, run_id)
    return get_run(svc, run_id)


def _board_sync(svc, run_id: str) -> None:
    """A run on the shared board moves its card (done → Done, waiting on you → Waiting). Never breaks the run."""
    try:
        svc.board.sync_run(run_id)
    except Exception:  # noqa: BLE001 - e.g. a database before migration 0014
        log.debug("board sync skipped for %s", run_id, exc_info=True)


def _lesson(svc, run_id: str, status: str) -> None:
    """After a run ends, keep one short lesson (memory kind note, trust medium) — the director recalls it next time."""
    conn = svc.db.conn
    run = conn.execute("SELECT goal, repairs, created_at FROM runs WHERE id=?", (run_id,)).fetchone()
    tasks = conn.execute("SELECT role, status FROM tasks WHERE run_id=?", (run_id,)).fetchall()
    workers = [t[0] for t in tasks if t[0] in ("researcher", "coder", "analyst")]
    failed = sum(1 for t in tasks if t[1] == "failed")
    roles = ", ".join(f"{workers.count(r)} {r}" for r in ("researcher", "coder", "analyst") if workers.count(r))
    goal = run[0].strip().rstrip("?.!")[:90]
    text = (f"Lesson from the research run on {goal}: {status} with {roles or 'no workers'}, {run[1]} repair cycle(s)"
            + (f", {failed} failed task(s)" if failed else "") + ".")
    try:
        svc.memory.remember(text, kind="note", source=("lesson", run_id))
    except Exception:  # noqa: BLE001 - a lesson must never break finishing the run
        pass


def _finish_run(svc, run_id: str, status: str, message: str, error: str | None = None) -> None:
    if status in ("done", "failed"):
        _lesson(svc, run_id, status)
    svc.db.conn.execute("UPDATE runs SET status=?, stage=?, error=?, finished_at=?, updated_at=? WHERE id=?",
                        (status, "final_report" if status == "done" else get_run(svc, run_id)["stage"], error, now(), now(), run_id))
    svc.events.emit(run_id, "done" if status == "done" else "status", message, stage="final_report" if status == "done" else None,
                    data={"status": status})
    _board_sync(svc, run_id)


# ---------------- claiming (leases) ----------------

def claim_next(svc, worker_id: str) -> dict | None:
    s = svc.settings.runtime
    conn = svc.db.conn
    from ..budget import over
    why = over(svc)
    if why:   # the daily cap: queued work waits (nothing is lost) until the 24-hour window moves on
        if _PAUSED.get("why") != why:
            _PAUSED["why"] = why
            from ..storage import activity
            activity(conn, "status", f"Background work paused: {why}", {"budget": why})
        return None
    _PAUSED.pop("why", None)
    with tx(conn, immediate=True):
        # Reclaim tasks whose worker died (lease expired). Their checkpoint lets them resume mid-loop.
        for t in conn.execute("SELECT id, run_id, attempt FROM tasks WHERE status='running' AND lease_expires_at < ?", (now(),)).fetchall():
            if t["attempt"] + 1 >= MAX_ATTEMPTS:
                conn.execute("UPDATE tasks SET status='failed', error='worker lost too many times', updated_at=? WHERE id=?", (now(), t["id"]))
            else:
                conn.execute("UPDATE tasks SET status='queued', lease_owner=NULL, attempt=attempt+1, updated_at=? WHERE id=?", (now(), t["id"]))
            svc.events.emit(t["run_id"], "status", "Worker lease expired — task requeued", task_id=t["id"])
        running = conn.execute("SELECT COUNT(*) FROM tasks WHERE status='running'").fetchone()[0]
        if running >= s.max_parallel_tasks:
            return None
        for t in rows(conn.execute(
                """SELECT t.* FROM tasks t JOIN runs r ON r.id=t.run_id
                   WHERE t.status='queued' AND r.status NOT IN ('canceled','failed','done') ORDER BY t.created_at""").fetchall()):
            deps = json.loads(t["depends_on"] or "[]")
            if deps:
                done = conn.execute(f"SELECT COUNT(*) FROM tasks WHERE id IN ({','.join('?' * len(deps))}) AND status='done'", deps).fetchone()[0]
                if done < len(deps):
                    continue
            conn.execute("UPDATE tasks SET status='running', lease_owner=?, lease_expires_at=?, heartbeat_at=?, updated_at=? WHERE id=?",
                         (worker_id, _ts(s.lease_seconds), now(), now(), t["id"]))
            t["status"], t["lease_owner"] = "running", worker_id
            return t
    return None


def heartbeat(svc, task_id: str, worker_id: str) -> bool:
    """Extend the lease. Returns False if the task/run was canceled (worker should stop)."""
    conn = svc.db.conn
    conn.execute("UPDATE tasks SET lease_expires_at=?, heartbeat_at=? WHERE id=? AND lease_owner=? AND status='running'",
                 (_ts(svc.settings.runtime.lease_seconds), now(), task_id, worker_id))
    r = conn.execute("SELECT t.status, r.status FROM tasks t JOIN runs r ON r.id=t.run_id WHERE t.id=?", (task_id,)).fetchone()
    return bool(r) and r[0] == "running" and r[1] != "canceled"


# ---------------- execution ----------------

def _build_input(svc, task: dict, run: dict) -> tuple[dict, list[str]]:
    inp = json.loads(task["input"]) if isinstance(task["input"], str) else dict(task["input"] or {})
    deps = json.loads(task["depends_on"] or "[]") if isinstance(task["depends_on"], str) else task["depends_on"]
    if task["role"] == "director":
        return inp, []
    inp["spec_md"] = run["spec"]
    art_ids: list[str] = []
    if task["role"] in ("researcher", "coder", "analyst") and deps:       # teammates this worker depends on
        outs = []
        for tid in deps:
            aid = svc.db.conn.execute("SELECT output_artifact_id FROM tasks WHERE id=?", (tid,)).fetchone()[0]
            if aid:
                outs.append(svc.artifacts.read_json(aid)); art_ids.append(aid)
        inp["prior_items"], inp["prior_findings"] = merge_evidence(outs)
    if task["role"] in ("writer", "verifier"):
        researcher_ids = deps if task["role"] == "writer" else json.loads(svc.db.conn.execute(
            "SELECT depends_on FROM tasks WHERE id=?", (deps[0],)).fetchone()[0])
        outs = []
        for tid in researcher_ids:
            aid = svc.db.conn.execute("SELECT output_artifact_id FROM tasks WHERE id=?", (tid,)).fetchone()[0]
            if aid:
                outs.append(svc.artifacts.read_json(aid)); art_ids.append(aid)
        inp["evidence_items"], inp["findings"] = merge_evidence(outs)
    if task["role"] == "verifier":
        aid = svc.db.conn.execute("SELECT output_artifact_id FROM tasks WHERE id=?", (deps[0],)).fetchone()[0]
        inp["report_md"] = svc.artifacts.read_json(aid)["markdown"]
        art_ids.append(aid)
    return inp, art_ids


async def execute_task(svc, task: dict, worker_id: str = "inline") -> None:
    run = get_run(svc, task["run_id"])
    persona = get_persona(run["persona"] if task["role"] == "researcher" else None, task["role"])
    role_cfg = svc.settings.roles.get(task["role"])
    cp = svc.db.conn.execute("SELECT state FROM checkpoints WHERE task_id=?", (task["id"],)).fetchone()
    inp, art_ids = _build_input(svc, task, run)
    provider_name = ((role_cfg.provider if role_cfg and role_cfg.provider else None) or run["provider"]
                     or (persona.provider if persona.provider != "default" else None))
    ctx = TaskCtx(svc=svc, run=run, task={**task, "input": inp}, persona=persona, provider_name=provider_name,
                  model=(role_cfg.model if role_cfg and role_cfg.model else "") or (persona.model if persona.model != "default" else "")
                  or ((run.get("model") or "") if run["provider"] and provider_name == run["provider"] else ""),  # the run's chosen model
                  checkpoint=json.loads(cp[0]) if cp else None)
    refresh_run(svc, run["id"])
    ctx.emit("stage", f"{persona.name} started: {task['title']}", status="running")
    try:
        output = await ROLE_FN[task["role"]](ctx)
    except NeedsInput as q:
        svc.db.conn.execute("UPDATE tasks SET status='awaiting_input', question=?, answer=NULL, lease_owner=NULL, updated_at=? WHERE id=?",
                            (q.question, now(), task["id"]))
        ctx.emit("question", q.question, kind=q.kind)
        refresh_run(svc, run["id"])
        return
    except Exception as exc:  # noqa: BLE001
        log.exception("task %s failed", task["id"])
        attempt = task.get("attempt", 0) + 1
        status = "failed" if attempt >= MAX_ATTEMPTS or "API key" in str(exc) or "privacy" in str(exc) else "queued"
        svc.db.conn.execute("UPDATE tasks SET status=?, attempt=?, error=?, lease_owner=NULL, updated_at=? WHERE id=?",
                            (status, attempt, str(exc)[:500], now(), task["id"]))
        ctx.emit("error", f"{task['title']} failed: {str(exc)[:300]}" + (" — will retry" if status == "queued" else ""))
        if status == "failed":
            svc.db.conn.execute("UPDATE runs SET error=? WHERE id=?", (str(exc)[:500], run["id"]))
        refresh_run(svc, run["id"])
        return
    kind = {"director": "spec", "researcher": "evidence", "coder": "evidence", "analyst": "evidence", "writer": "report",
            "verifier": "verification"}[task["role"]]
    art = ctx.save_artifact(kind, task["title"], output)
    svc.db.conn.execute("UPDATE tasks SET status='done', output_artifact_id=?, lease_owner=NULL, updated_at=? WHERE id=?",
                        (art["id"], now(), task["id"]))
    ctx.emit("artifact", f"Saved {kind}", artifact_id=art["id"], kind=kind, input_artifact_ids=art_ids)
    _advance(svc, run["id"], task, output)
    refresh_run(svc, run["id"])


def _advance(svc, run_id: str, task: dict, output: dict) -> None:
    s = svc.settings.runtime
    run = get_run(svc, run_id)
    if task["role"] == "director":
        svc.db.conn.execute("UPDATE runs SET spec=?, updated_at=? WHERE id=?", (output["spec_md"], now(), run_id))
        if s.require_spec_approval:
            svc.db.conn.execute("INSERT INTO approvals (id, run_id, task_id, kind, request, created_at) VALUES (?,?,?,?,?,?)",
                                (new_id("apr"), run_id, task["id"], "spec", json.dumps({"spec_md": output["spec_md"]}), now()))
            svc.events.emit(run_id, "question", "Review the spec: approve it, edit it, or tell me what to change.", stage="planning",
                            data={"kind": "spec", "spec_md": output["spec_md"]})
        else:
            plan_tasks(svc, run_id, output["spec_md"])
    elif task["role"] == "verifier":
        if output.get("hold"):     # publish-safety: never auto-fixed, the owner decides whether this can leave
            svc.db.conn.execute("INSERT INTO approvals (id, run_id, task_id, kind, request, created_at) VALUES (?,?,?,?,?,?)",
                                (new_id("apr"), run_id, task["id"], "accept_report",
                                 json.dumps({"issues": output["issues"], "hold": output["hold"]}), now()))
            svc.events.emit(run_id, "question", f"Held for you (publish safety): {output['hold'][:300]}. Accept it anyway? "
                            "(yes / no / or say what to change)", stage="verifying",
                            data={"kind": "accept_report", "issues": output["issues"], "hold": output["hold"]})
        elif output["passed"]:
            report = _rests_on(svc, run_id, output) or svc.artifacts.latest(run_id, "report")
            _draft_decision(svc, run, output)
            _finish_run(svc, run_id, "done", "Final report ready", None)
            svc.events.emit(run_id, "artifact", "Final report", stage="final_report", data={"artifact_id": report["id"] if report else None, "kind": "report"})
        elif run["repairs"] < s.max_repairs:
            _repair(svc, run, task, output["issues"])
        else:
            svc.db.conn.execute("INSERT INTO approvals (id, run_id, task_id, kind, request, created_at) VALUES (?,?,?,?,?,?)",
                                (new_id("apr"), run_id, task["id"], "accept_report", json.dumps({"issues": output["issues"]}), now()))
            svc.events.emit(run_id, "question", "The verifier still found issues after a repair. Accept the report anyway? "
                            "(yes / no / or say what to change)",
                            stage="verifying", data={"kind": "accept_report", "issues": output["issues"]})


def _rests_on(svc, run_id: str, verification: dict) -> dict | None:
    """A passed report gets its reasoning made inspectable: the conclusion, the assumptions it needs, and what would flip
    it (from the verifier's logic check). Saved as a new report version, so the old one stays as written."""
    assumptions = [i["detail"] for i in verification.get("issues", []) if i["type"] == "assumption"]
    flips = verification.get("flips_if") or []
    if not (assumptions or flips):
        return None
    latest = svc.artifacts.latest(run_id, "report")
    if not latest:
        return None
    report = svc.artifacts.read_json(latest["id"])
    lines = ["## What this rests on"]
    if verification.get("conclusion"):
        lines.append(f"**Conclusion:** {verification['conclusion']}")
    lines += [f"- Assumes: {a}" for a in assumptions] + [f"- Would change if: {f}" for f in flips]
    body, sep, sources = report["markdown"].partition("\n## Sources")
    report["markdown"] = body.rstrip() + "\n\n" + "\n".join(lines) + "\n" + (sep + sources if sep else "")
    return svc.artifacts.save(run_id, latest["task_id"], "report", latest["title"], report)


def _draft_decision(svc, run: dict, verification: dict) -> None:
    """A run whose deliverable is a decision leaves a draft decision record (decided_by kbos) for you to confirm."""
    spec = parse_spec(run.get("spec") or "")
    if spec.get("deliverable", "").strip().lower() != "decision":
        return
    try:
        d = svc.decisions.record(spec["title"], verification.get("conclusion", ""), question=spec.get("objective", ""),
                                 assumptions=[i["detail"] for i in verification.get("issues", []) if i["type"] == "assumption"],
                                 flips_if=verification.get("flips_if") or [], evidence_ids=[run["id"]], decided_by="kbos",
                                 review="30d", run_id=run["id"])
    except Exception:  # noqa: BLE001 - a draft must never break finishing the run (e.g. database before migration 0013)
        return
    svc.events.emit(run["id"], "status", f"Draft decision {d['id']} saved: confirm it with `kbos decide confirm {d['id']}`",
                    data={"decision_id": d["id"]})


def _repair(svc, run: dict, verifier_task: dict, issues: list[dict]) -> None:
    """One bounded repair: missing evidence → extra research + rewrite; otherwise rewrite with the issues."""
    conn = svc.db.conn
    deps = verifier_task["depends_on"]
    writer_id = (json.loads(deps) if isinstance(deps, str) else deps)[0]
    researchers = json.loads(conn.execute("SELECT depends_on FROM tasks WHERE id=?", (writer_id,)).fetchone()[0])
    with tx(conn):
        conn.execute("UPDATE runs SET repairs=repairs+1, updated_at=? WHERE id=?", (now(), run["id"]))
        missing = [i for i in issues if i["type"] == "missing_evidence"][:2]
        extra = [_add_task(svc, run["id"], "researcher", f"Repair research: {i['detail'][:70]}", {"question": i["detail"][:300]}) for i in missing]
        w = _add_task(svc, run["id"], "writer", "Rewrite the report", {"issues": issues}, researchers + extra)
        _add_task(svc, run["id"], "verifier", "Re-verify the report", {}, [w])
    svc.events.emit(run["id"], "status", f"Repairing: {len(issues)} issue(s), {len(extra)} extra research task(s)", stage="writing")


# ---------------- human input ----------------

def answer_task(svc, run_id: str, answer: str, task_id: str | None = None) -> dict:
    conn = svc.db.conn
    answer = answer.strip()
    approval = conn.execute("SELECT * FROM approvals WHERE run_id=? AND decision IS NULL ORDER BY created_at LIMIT 1", (run_id,)).fetchone()
    if approval and not task_id:
        ok = answer.lower() in APPROVE_WORDS
        if approval["kind"] == "spec":
            edited = answer.startswith("#") or "\n## " in answer
            decision = "approved" if ok or edited else "rejected"
            conn.execute("UPDATE approvals SET decision=?, decided_at=? WHERE id=?", (decision, now(), approval["id"]))
            run = get_run(svc, run_id)
            if decision == "approved":
                plan_tasks(svc, run_id, answer if edited else run["spec"])
            else:
                _add_task(svc, run_id, "director", "Revise the spec", {"goal": run["goal"], "feedback": answer})
                svc.events.emit(run_id, "status", "Revising the spec with your feedback", stage="planning")
        else:  # accept_report
            rejected = answer.lower() in REJECT_WORDS
            conn.execute("UPDATE approvals SET decision=?, decided_at=? WHERE id=?",
                         ("approved" if ok else "rejected" if rejected else "revise", now(), approval["id"]))
            if ok:
                _finish_run(svc, run_id, "done", "Report accepted with known issues")
            elif rejected:
                _finish_run(svc, run_id, "failed", "Report rejected by you", "rejected by user")
            else:
                _revise(svc, run_id, answer)
        return refresh_run(svc, run_id)
    q = "SELECT id FROM tasks WHERE run_id=? AND status='awaiting_input'" + (" AND id=?" if task_id else "") + " ORDER BY updated_at LIMIT 1"
    t = conn.execute(q, (run_id, task_id) if task_id else (run_id,)).fetchone()
    if not t:
        raise LookupError("nothing is waiting for an answer on this run")
    conn.execute("UPDATE tasks SET answer=?, status='queued', updated_at=? WHERE id=?", (answer, now(), t["id"]))
    svc.events.emit(run_id, "status", "Answer received — resuming", task_id=t["id"])
    return refresh_run(svc, run_id)


def _revise(svc, run_id: str, feedback: str) -> None:
    """Your comment on a report → the writer rewrites it from the same evidence with your notes, then it is re-verified.
    You never re-explain the task; the earlier report stays as its own artifact version."""
    conn = svc.db.conn
    w = conn.execute("SELECT depends_on FROM tasks WHERE run_id=? AND role='writer' AND status='done' ORDER BY created_at DESC LIMIT 1",
                     (run_id,)).fetchone()
    if not w:
        raise LookupError("this run has no finished report to revise")
    run = get_run(svc, run_id)
    # a revision is a new piece of work: give it room even when the run already spent its budget (or it writes nothing)
    budget = max(run["budget_tokens"] or 0, (run["tokens_used"] or 0) + max(REVISE_TOKENS, (run["budget_tokens"] or 0) // 3))
    with tx(conn):
        conn.execute("UPDATE runs SET status='running', stage='writing', error=NULL, finished_at=NULL, budget_tokens=?, updated_at=? "
                     "WHERE id=?", (budget, now(), run_id))
        writer = _add_task(svc, run_id, "writer", "Revise with your feedback",
                           {"issues": [{"type": "requirement", "detail": f"the owner asked: {feedback[:1500]}"}]}, json.loads(w[0]))
        _add_task(svc, run_id, "verifier", "Re-verify the revised report", {}, [writer])
    svc.events.emit(run_id, "status", "Revising the report with your feedback", stage="writing", data={"status": "running"})


def revise_run(svc, run_id: str, feedback: str) -> dict:
    """`kbos revise`: reopen a finished run (or one waiting on accept_report) with your feedback."""
    run = get_run(svc, run_id)
    if not run:
        raise LookupError(f"no run {run_id}")
    if not feedback.strip():
        raise ValueError("say what to change")
    pending = svc.db.conn.execute("SELECT 1 FROM approvals WHERE run_id=? AND decision IS NULL AND kind='accept_report'", (run_id,)).fetchone()
    if pending:
        return answer_task(svc, run_id, feedback)
    if run["status"] not in ("done", "failed"):
        raise ValueError(f"run is {run['status']}; revise it once it has finished")
    _revise(svc, run_id, feedback.strip())
    return refresh_run(svc, run_id)


def cancel_run(svc, run_id: str) -> None:
    conn = svc.db.conn
    with tx(conn):
        conn.execute("UPDATE tasks SET status='canceled', lease_owner=NULL, updated_at=? WHERE run_id=? AND status NOT IN ('done','failed')", (now(), run_id))
        conn.execute("UPDATE runs SET status='canceled', finished_at=?, updated_at=? WHERE id=?", (now(), now(), run_id))
    svc.events.emit(run_id, "status", "Run canceled", data={"status": "canceled"})


def retry_task(svc, task_id: str) -> None:
    conn = svc.db.conn
    t = conn.execute("SELECT run_id FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not t:
        raise LookupError(task_id)
    with tx(conn):
        conn.execute("UPDATE tasks SET status='queued', error=NULL, attempt=0, updated_at=? WHERE id=?", (now(), task_id))
        conn.execute("UPDATE runs SET status='queued', error=NULL, finished_at=NULL, updated_at=? WHERE id=?", (now(), t["run_id"]))
    svc.events.emit(t["run_id"], "status", "Task requeued by you", task_id=task_id)
    refresh_run(svc, t["run_id"])


def workers_board(svc) -> list[dict]:
    """Every active task with what it is doing right now (last event) — the Workers screen."""
    conn = svc.db.conn
    tasks = rows(conn.execute(
        """SELECT t.id, t.run_id, t.role, t.title, t.status, t.question, t.error, t.attempt, t.heartbeat_at, t.updated_at,
                  r.goal, r.persona FROM tasks t JOIN runs r ON r.id=t.run_id
           WHERE t.status IN ('queued','running','awaiting_input','failed') OR t.updated_at >= ?
           ORDER BY t.updated_at DESC LIMIT 60""", (_ts(-3600),)).fetchall())
    for t in tasks:
        ev = conn.execute("SELECT message, type, created_at FROM events WHERE task_id=? ORDER BY id DESC LIMIT 1", (t["id"],)).fetchone()
        t["last_event"] = dict(ev) if ev else None
    return tasks
