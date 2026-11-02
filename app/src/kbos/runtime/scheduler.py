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
               approved: bool = False, budget_tokens: int | None = None, model: str | None = None, kind: str = "research",
               crew_meta: dict | None = None, max_workers: int | None = None) -> dict:
    """crew_meta / max_workers come from a team template (runtime/teams.py): per-seat model and deliverable files, and
    the team's larger crew cap."""
    s = svc.settings
    run_id, ts = new_id("run"), now()
    with tx(svc.db.conn):
        svc.db.conn.execute(
            """INSERT INTO runs (id, kind, goal, spec, status, stage, persona, provider, model, budget_tokens, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, kind, goal, spec or "", "queued", "planning", persona or "researcher", provider or "",
             model or (s.providers.get(provider or s.models.default).model if (provider or s.models.default) in s.providers else ""),
             budget_tokens or s.runtime.default_budget_tokens, ts, ts))
    svc.events.emit(run_id, "status", f"Run created: {goal[:120]}", stage="planning", data={"status": "queued"})
    if spec and approved:
        plan_tasks(svc, run_id, spec, crew_meta=crew_meta, max_workers=max_workers)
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
    run["stale"] = svc.artifacts.stale(run_id)            # replaced or made from something replaced (M67)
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


def plan_tasks(svc, run_id: str, spec_md: str, crew_meta: dict | None = None, max_workers: int | None = None) -> None:
    """Approved spec → its crew (a small DAG of researcher/coder/analyst workers, parallel where they don't depend on each
    other) or one researcher per question → the writer (editor) merges everything → verifier.
    crew_meta = {label: {model, outputs}} from a team template; max_workers = that team's cap."""
    spec = parse_spec(spec_md)
    crew = (spec.get("crew") or [])[: max_workers or svc.settings.runtime.max_workers]
    crew_meta = crew_meta or {}
    with tx(svc.db.conn):
        svc.db.conn.execute("UPDATE runs SET spec=?, stage='researching', status='queued', updated_at=? WHERE id=?", (spec_md, now(), run_id))
        if crew:
            by_label: dict[str, str] = {}
            for w in crew:
                deps = [by_label[a] for a in w.get("after", []) if a in by_label]
                by_label[w["label"]] = _add_task(svc, run_id, w["role"], f"{w['role'].capitalize()} · {w['label']}",
                                                 {"question": w["brief"], "label": w["label"],
                                                  **({"specialist": w["specialist"]} if w.get("specialist") else {}),
                                                  **{k: v for k, v in crew_meta.get(w["label"], {}).items()
                                                     if k in ("model", "outputs", "tools", "shape") and v}}, deps)
            workers = list(by_label.values())
        else:
            workers = [_add_task(svc, run_id, "researcher", f"Research: {q[:80]}", {"question": q}) for q in spec["questions"][:4]]
        review = crew_meta.get("_review", {})          # a team's editor and reviewer models (strong, usually)
        writer = _add_task(svc, run_id, "writer", "Write the report",
                           {"model": review["writer_model"]} if review.get("writer_model") else {}, workers)
        _add_task(svc, run_id, "verifier", "Verify the report", {"model": review["model"]} if review.get("model") else {},
                  [writer])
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
             "writer": "writing", "verifier": "verifying", "council": "council", "loop": "loop"}.get(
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


def _finish_run(svc, run_id: str, status: str, message: str, error: str | None = None, outcome: str = "done") -> None:
    if status in ("done", "failed"):
        _lesson(svc, run_id, status)
    svc.db.conn.execute("UPDATE runs SET status=?, stage=?, error=?, finished_at=?, updated_at=? WHERE id=?",
                        (status, "final_report" if status == "done" else get_run(svc, run_id)["stage"], error, now(), now(), run_id))
    from .grants import end_for_run
    end_for_run(svc.db.conn, run_id, f"the job's run finished ({status})")     # M65: access ends with the job
    if status == "done" and not svc.settings.public:   # finished work becomes searchable experience (M37)
        try:
            from ..memory.episodic import work
            work.capture(svc, run_id, outcome)
        except Exception:  # noqa: BLE001 - capture must never break finishing a run (e.g. before migration 0023)
            log.debug("work record skipped for %s", run_id, exc_info=True)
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


def heartbeat(svc, task_id: str, worker_id: str, attempt: int | None = None) -> bool:
    """Extend the lease. Returns False if the task/run was canceled, or if this copy is stale: its lease expired and the
    task was reclaimed (attempt moved on), even by this same worker. Then the worker stops it, so one task never runs
    twice at once."""
    conn = svc.db.conn
    conn.execute("UPDATE tasks SET lease_expires_at=?, heartbeat_at=? WHERE id=? AND lease_owner=? AND status='running'"
                 + (" AND attempt=?" if attempt is not None else ""),
                 (_ts(svc.settings.runtime.lease_seconds), now(), task_id, worker_id,
                  *([attempt] if attempt is not None else [])))
    r = conn.execute("SELECT t.status, r.status, t.attempt FROM tasks t JOIN runs r ON r.id=t.run_id WHERE t.id=?",
                     (task_id,)).fetchone()
    return bool(r) and r[0] == "running" and r[1] != "canceled" and (attempt is None or r[2] == attempt)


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
    run_persona = run["persona"] or ""
    persona = get_persona(None if run_persona.startswith("@") else run_persona,
                          "director" if task["role"] in ("council", "loop") else task["role"])   # a role mismatch → that role's default
    raw_inp = task.get("input") or {}
    specialist = (json.loads(raw_inp) if isinstance(raw_inp, str) else raw_inp).get("specialist")
    if not specialist and run_persona.startswith("@") and task["role"] in ("researcher", "coder", "analyst", "writer"):
        specialist = run_persona                          # `kbos dispatch --specialist`: the whole crew takes that lens
    if specialist:
        from dataclasses import replace

        from .specialists import get as get_specialist
        from .specialists import lens
        if sp := get_specialist(svc.settings, specialist):
            persona = replace(persona, name=f"{persona.name} @{sp['slug']}",
                              instructions=(persona.instructions.strip() + "\n\n" + lens(sp)).strip())
    role_cfg = svc.settings.roles.get(task["role"])
    cp = svc.db.conn.execute("SELECT state FROM checkpoints WHERE task_id=?", (task["id"],)).fetchone()
    inp, art_ids = _build_input(svc, task, run)
    used = svc.artifacts.snapshot(art_ids)                # what this task read, hashed now (M67 relationship check)
    provider_name = ((role_cfg.provider if role_cfg and role_cfg.provider else None) or run["provider"]
                     or (persona.provider if persona.provider != "default" else None))
    model = ((role_cfg.model if role_cfg and role_cfg.model else "") or (persona.model if persona.model != "default" else "")
             or ((run.get("model") or "") if run["provider"] and provider_name == run["provider"] else ""))  # the run's chosen model
    source = ("role setting" if role_cfg and (role_cfg.provider or role_cfg.model) else "run" if run["provider"]
              else "persona" if persona.provider != "default" else "default")
    # precedence (M67): seat model → [routes] shape → [roles.<role>] → run → persona → default
    seat = str(inp.get("model") or "")                    # a team seat's "provider/model" (cheap to draft, strong to review)
    route = str(svc.settings.routes.get(str(inp.get("shape") or ""), "")) if inp.get("shape") else ""
    if "/" in seat and seat.split("/", 1)[0] in svc.settings.providers:
        provider_name, model, source = seat.split("/", 1)[0], seat.split("/", 1)[1], "seat model"
    elif "/" in route and route.split("/", 1)[0] in svc.settings.providers:
        provider_name, model, source = route.split("/", 1)[0], route.split("/", 1)[1], f"route {inp['shape']}"
    from ..providers import health
    wanted = provider_name or svc.settings.models.default
    chosen, why = health.pick(svc.settings, wanted)
    if chosen is None:                                    # nothing works right now: fail clearly; Retry once one is back
        _fail(svc, task, run, why, attempt=task.get("attempt", 0))
        return
    if chosen != wanted:                                  # fallback: the pinned model belongs to the provider that's down
        provider_name, model = chosen, ""
    if inp.get("tools"):                                  # a team seat's tool grants (Station view): narrow, never widen
        from dataclasses import replace

        from .teams import grant_ok
        persona = replace(persona, allowed_tools=[t for t in inp["tools"]
                                                  if grant_ok(svc.settings, persona.allowed_tools, t)])
    if inp.get("outputs") and task["role"] in ("researcher", "coder", "analyst", "writer"):
        from dataclasses import replace
        names = ", ".join(inp["outputs"])
        persona = replace(persona, allowed_tools=list(dict.fromkeys([*persona.allowed_tools, "write_output"])))
        inp["question"] = (f"{inp.get('question', '')}\n\nDeliver these files with write_output (whole file each time): "
                           f"{names}. They are what the user takes away; your evidence and notes still go in your answer.")
    routed = _route_line(svc, task, provider_name or svc.settings.models.default, model, source,
                         specialist, wanted if chosen != wanted else "")
    svc.db.conn.execute("UPDATE tasks SET routed=? WHERE id=?", (routed, task["id"]))
    ctx = TaskCtx(svc=svc, run=run, task={**task, "input": inp}, persona=persona, provider_name=provider_name, model=model,
                  checkpoint=json.loads(cp[0]) if cp else None)
    if why:
        ctx.emit("status", f"Fallback: {why}", fallback=why)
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
        from ..providers import ProviderError
        if isinstance(exc, ProviderError) and (kind := health.mark(exc.provider, exc)):
            nxt, _ = health.pick(svc.settings, exc.provider)
            if nxt:                                       # another provider works: requeue now, without spending an attempt
                svc.db.conn.execute("UPDATE tasks SET status='queued', error=?, lease_owner=NULL, updated_at=? WHERE id=?",
                                    (f"{exc.provider} {kind.replace('_', ' ')} — moving to {nxt}", now(), task["id"]))
                ctx.emit("status", f"{exc.provider} {kind.replace('_', ' ')}: {str(exc)[:160]} — moving to {nxt}", fallback=nxt)
                refresh_run(svc, run["id"])
                return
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
    if inp.get("outputs") and task["role"] != "verifier":
        from ..tools.actions import missing_outputs
        missing = missing_outputs(svc, run["id"], inp["outputs"])
        from .turn_loop import WRITE_RESERVE
        room = ctx.budget_left() > int((run.get("budget_tokens") or 0) * WRITE_RESERVE)  # no budget = no point retrying
        if missing and not inp.get("output_retry") and room:   # once: send it back to write the files it owes
            raw = json.loads(task["input"]) if isinstance(task["input"], str) else dict(task["input"] or {})
            svc.db.conn.execute("UPDATE tasks SET status='queued', input=?, lease_owner=NULL, updated_at=? WHERE id=?",
                                (json.dumps({**raw, "output_retry": True}), now(), task["id"]))
            svc.db.conn.execute("DELETE FROM checkpoints WHERE task_id=?", (task["id"],))
            ctx.emit("status", f"Missing deliverables: {', '.join(missing)} — sent back once to write them")
            refresh_run(svc, run["id"])
            return
        if missing:
            ctx.emit("error", f"Still missing {'after a retry' if inp.get('output_retry') else '(no budget left to retry)'}: "
                     f"{', '.join(missing)}")
    kind = {"director": "spec", "researcher": "evidence", "coder": "evidence", "analyst": "evidence", "writer": "report",
            "verifier": "verification", "council": "report", "loop": "report"}[task["role"]]
    prior = [r[0] for r in svc.db.conn.execute("SELECT output_artifact_id FROM tasks WHERE id IN (?, ?)",
                                                (task["id"], str(inp.get("replaces") or ""))) if r[0]]
    art = ctx.save_artifact(kind, task["title"], output, inputs=used)
    svc.db.conn.execute("UPDATE tasks SET status='done', output_artifact_id=?, lease_owner=NULL, error=NULL, updated_at=? WHERE id=?",
                        (art["id"], now(), task["id"]))
    ctx.emit("artifact", f"Saved {kind}", artifact_id=art["id"], kind=kind, input_artifact_ids=art_ids)
    _relationship(svc, run["id"], task, art, used, prior)
    _advance(svc, run["id"], task, output)
    refresh_run(svc, run["id"])


def check_event(svc, run_id: str, task_id: str | None, tier: str, passed: bool, detail: str = "") -> None:
    """One acceptance check, by tier (M67): structure (it parses, the declared shape), relationship (made from the current
    accepted inputs), outcome (it serves the brief: the verifier, then you)."""
    svc.events.emit(run_id, "check", f"{tier} check {'passed' if passed else 'failed'}" + (f": {detail[:300]}" if detail else ""),
                    task_id=task_id, data={"tier": tier, "passed": passed, "detail": detail[:1000]})


def _relationship(svc, run_id: str, task: dict, art: dict, used: list[dict], prior: list[str]) -> None:
    """After a task saves its result: (1) the relationship check, were its inputs replaced while it worked? then its
    result is stale, kept but flagged; (2) the result replaces this task's earlier one (a rerun) or the task it names in
    `replaces` (a rewrite), and everything made from that is marked stale (M67)."""
    try:
        problems = svc.artifacts.relationship(used)
        if used:
            check_event(svc, run_id, task["id"], "relationship", not problems, "; ".join(problems))
        if problems:
            svc.db.conn.execute("UPDATE artifacts SET stale_reason=? WHERE id=?", ("; ".join(problems)[:500], art["id"]))
        for old in prior:
            for aid in svc.artifacts.supersede(old, art["id"]):
                svc.events.emit(run_id, "artifact_stale", f"{aid} is stale: made from {old}, which {art['id']} replaced",
                                task_id=task["id"], data={"artifact_id": aid, "replaced": old, "by": art["id"]})
    except Exception:  # noqa: BLE001 - before migration 0042 the checks are skipped, never the run
        log.debug("relationship check skipped", exc_info=True)


def _route_line(svc, task: dict, provider: str, model: str, source: str, specialist: str | None,
                fell_from: str) -> str:
    """Why this task went to this agent and model, in one line (the Workers screen's router line)."""
    model = model or (svc.settings.providers[provider].model if provider in svc.settings.providers else "")
    who = task["role"] + (f" @{str(specialist).lstrip('@')}" if specialist else "")
    line = f"{who} · {provider}/{model} ({source})" if model else f"{who} · {provider} ({source})"
    return line + (f" ← fallback from {fell_from}" if fell_from else "")


def _fail(svc, task: dict, run: dict, reason: str, attempt: int) -> None:
    svc.db.conn.execute("UPDATE tasks SET status='failed', attempt=?, error=?, lease_owner=NULL, updated_at=? WHERE id=?",
                        (max(attempt, MAX_ATTEMPTS), reason[:500], now(), task["id"]))
    svc.db.conn.execute("UPDATE runs SET error=? WHERE id=?", (reason[:500], run["id"]))
    svc.events.emit(run["id"], "error", f"{task['title']} failed: {reason[:300]}", task_id=task["id"])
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
    elif task["role"] == "loop":
        lp = output.get("loop") or {}
        _finish_run(svc, run_id, "done", f"Loop {'passed' if lp.get('passed') else 'finished'}: {lp.get('score', 0)}/100 "
                    f"({' → '.join(map(str, lp.get('scores') or []))})", None, outcome="passed" if lp.get("passed") else "done")
        svc.events.emit(run_id, "artifact", "Loop result", stage="final_report",
                        data={"artifact_id": svc.artifacts.latest(run_id, "report")["id"], "kind": "report",
                              "score": lp.get("score"), "passed": lp.get("passed")})
    elif task["role"] == "council":
        report = svc.artifacts.latest(run_id, "report")
        _finish_run(svc, run_id, "done", f"Council verdict: {output.get('verdict', {}).get('label', 'ready')}", None)
        svc.events.emit(run_id, "artifact", "Council verdict", stage="final_report",
                        data={"artifact_id": report["id"] if report else None, "kind": "report"})
    elif task["role"] == "verifier":
        try:                       # issues that keep coming back become a *proposed* lesson (used only once you approve)
            from ..memory.episodic.episodes import record_run
            from ..memory.procedural import lessons
            ep = record_run(svc, run, "run", output.get("passed"), output.get("issues") or [])   # 05-record
            try:                   # every verification's rubric verdicts, pass or fail (memory/episodic/work.py, M37)
                from ..memory.episodic import work
                work.record_verdicts(svc.db.conn, run_id, parse_spec(run.get("spec") or "").get("rubrics") or [],
                                     output.get("issues") or [])
            except Exception:  # noqa: BLE001 - before migration 0023
                log.debug("rubric verdicts skipped", exc_info=True)
            for p in lessons.note_issues(svc.db.conn, svc.settings, lesson_scope(run), output.get("issues") or [],
                                         run_id, "verifier", episode_id=ep["id"]):
                svc.events.emit(run_id, "status", f"Proposed a lesson for you to review: {p['text'][:140]}",
                                data={"lesson_id": p["id"]})
        except Exception:  # noqa: BLE001 - learning must never break finishing a run (e.g. before migration 0018)
            log.debug("lesson signals skipped", exc_info=True)
        check_event(svc, run_id, task["id"], "outcome", bool(output.get("passed")),
                    "; ".join(f"({i['type']}) {i['detail']}" for i in output.get("issues") or [])[:1000])
        missing = _missing_deliverables(svc, run_id)
        if missing:
            issue = {"type": "missing_output", "detail": "Deliverables never written: " + ", ".join(missing)}
            output = {**output, "passed": False, "issues": [*output.get("issues", []), issue]}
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
            _finish_run(svc, run_id, "done", "Final report ready", None, outcome="passed")
            svc.events.emit(run_id, "artifact", "Final report", stage="final_report", data={"artifact_id": report["id"] if report else None, "kind": "report"})
        elif run["repairs"] < s.max_repairs and not missing:   # a rewrite can't create a seat's files: you decide
            _repair(svc, run, task, output["issues"])
        else:
            svc.db.conn.execute("INSERT INTO approvals (id, run_id, task_id, kind, request, created_at) VALUES (?,?,?,?,?,?)",
                                (new_id("apr"), run_id, task["id"], "accept_report", json.dumps({"issues": output["issues"]}), now()))
            why = (f"Some deliverables were never written ({', '.join(missing)})" if missing
                   else "The verifier still found issues after a repair")
            svc.events.emit(run_id, "question", f"{why}. Accept the report anyway? "
                            "(yes / no / or say what to change)",
                            stage="verifying", data={"kind": "accept_report", "issues": output["issues"]})


def _missing_deliverables(svc, run_id: str) -> list[str]:
    """Every file a team seat declared (task input `outputs`) that its run's workspace still lacks."""
    from ..tools.actions import missing_outputs
    wanted: list[str] = []
    for (raw,) in svc.db.conn.execute("SELECT input FROM tasks WHERE run_id=? AND role != 'verifier'", (run_id,)):
        try:
            wanted += json.loads(raw or "{}").get("outputs") or []
        except ValueError:
            continue
    return missing_outputs(svc, run_id, list(dict.fromkeys(wanted))) if wanted else []


def _rests_on(svc, run_id: str, verification: dict) -> dict | None:
    """A passed report gets its reasoning made inspectable: the conclusion, the assumptions it needs, and what would flip
    it (from the verifier's logic check) and what is still unchecked (the honest close, M67). Saved as a new report version, so the old one stays as written."""
    assumptions = [i["detail"] for i in verification.get("issues", []) if i["type"] == "assumption"]
    flips = verification.get("flips_if") or []
    residual = (verification.get("close") or {}).get("residual") or []
    if not (assumptions or flips or residual):
        return None
    latest = svc.artifacts.latest(run_id, "report")
    if not latest:
        return None
    report = svc.artifacts.read_json(latest["id"])
    lines = ["## What this rests on"]
    if verification.get("conclusion"):
        lines.append(f"**Conclusion:** {verification['conclusion']}")
    lines += [f"- Assumes: {a}" for a in assumptions] + [f"- Would change if: {f}" for f in flips]
    lines += [f"- Not yet checked ({r['bin']}): {r['item']}" for r in residual]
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
        models = {r: (json.loads(raw or "{}").get("model") or "") for r, raw in conn.execute(
            "SELECT role, input FROM tasks WHERE run_id=? AND role IN ('writer','verifier') ORDER BY created_at", (run["id"],))}
        w = _add_task(svc, run["id"], "writer", "Rewrite the report",
                      {"issues": issues, "replaces": writer_id, **({"model": models["writer"]} if models.get("writer") else {})},
                      researchers + extra)
        _add_task(svc, run["id"], "verifier", "Re-verify the report",
                  {"replaces": verifier_task["id"], **({"model": models["verifier"]} if models.get("verifier") else {})}, [w])
    svc.events.emit(run["id"], "status", f"Repairing: {len(issues)} issue(s), {len(extra)} extra research task(s)", stage="writing")


# ---------------- human input ----------------

def _log_mistake(svc, run_id: str, what: str, should: str, category: str = "incomplete") -> None:
    """M54: a report or spec you turned down goes into the mistake log (never blocks the reject or revise itself)."""
    from ..memory.procedural import failures
    run = get_run(svc, run_id) or {}
    failures.safe_record(svc.db.conn, run.get("goal") or run_id, what, should, agent=lesson_scope(run) if run else "",
                         category=category, severity=2, fix=should, ref=f"run:{run_id}", model=run.get("model") or "")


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
                _log_mistake(svc, run_id, "wrote a spec you turned down", answer if answer.lower() not in REJECT_WORDS else "",
                             "ignored-instruction")
                _add_task(svc, run_id, "director", "Revise the spec", {"goal": run["goal"], "feedback": answer})
                svc.events.emit(run_id, "status", "Revising the spec with your feedback", stage="planning")
        else:  # accept_report
            rejected = answer.lower() in REJECT_WORDS
            conn.execute("UPDATE approvals SET decision=?, decided_at=? WHERE id=?",
                         ("approved" if ok else "rejected" if rejected else "revise", now(), approval["id"]))
            if ok:
                _finish_run(svc, run_id, "done", "Report accepted with known issues", outcome="accepted")
            elif rejected:
                _log_mistake(svc, run_id, "delivered a report you rejected", "")
                _finish_run(svc, run_id, "failed", "Report rejected by you", "rejected by user")
            else:
                _log_mistake(svc, run_id, "delivered a report you sent back", answer)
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


def lesson_scope(run: dict) -> str:
    """Who a lesson from this run is for: its team when it was a team run, else the writer (who wrote the report)."""
    from .teams import team_of
    return f"team:{team_of(run)}" if team_of(run) else "role:writer"


def revise_run(svc, run_id: str, feedback: str, keep: bool = False) -> dict:
    """`kbos revise`: reopen a finished run (or one waiting on accept_report) with your feedback.
    keep = also save the feedback as a standing lesson, so the next run starts from it (`--keep`)."""
    run = get_run(svc, run_id)
    if not run:
        raise LookupError(f"no run {run_id}")
    if not feedback.strip():
        raise ValueError("say what to change")
    ep_id = None
    try:                           # 05-record: your revise is an outcome — the result wasn't right — in your own words
        from ..memory.episodic import episodes
        from ..memory.procedural import lessons as _l
        ep = episodes.record(svc.db.conn, "revise", run.get("goal") or run_id, "bad", ref=run_id,
                             actions={"lesson_ids": episodes.run_lesson_ids(svc, run_id)}, feedback=feedback.strip())
        ep_id = ep["id"]
        _l.score_use(svc.db.conn, ep["actions"]["lesson_ids"], ep_id, good=False)
    except Exception:  # noqa: BLE001 - recording must never block a revise (e.g. before migration 0019)
        log.debug("revise episode skipped", exc_info=True)
    if keep:
        from ..memory.procedural import lessons
        lessons.add(svc.db.conn, feedback.strip()[:400], lesson_scope(run), source="revise", run_id=run_id,
                    supporting_episodes=[ep_id] if ep_id else None)
        svc.events.emit(run_id, "status", f"Saved as a lesson for {lesson_scope(run)}: {feedback.strip()[:120]}")
    pending = svc.db.conn.execute("SELECT 1 FROM approvals WHERE run_id=? AND decision IS NULL AND kind='accept_report'", (run_id,)).fetchone()
    if pending:
        return answer_task(svc, run_id, feedback)
    if run["status"] not in ("done", "failed"):
        raise ValueError(f"run is {run['status']}; revise it once it has finished")
    _log_mistake(svc, run_id, "finished work you sent back", feedback.strip())
    _revise(svc, run_id, feedback.strip())
    return refresh_run(svc, run_id)


def cancel_run(svc, run_id: str) -> None:
    conn = svc.db.conn
    with tx(conn):
        conn.execute("UPDATE tasks SET status='canceled', lease_owner=NULL, updated_at=? WHERE run_id=? AND status NOT IN ('done','failed')", (now(), run_id))
        conn.execute("UPDATE runs SET status='canceled', finished_at=?, updated_at=? WHERE id=?", (now(), now(), run_id))
    from .grants import end_for_run
    end_for_run(conn, run_id, "the job's run was canceled")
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


def retry_failed(svc) -> int:
    """Requeue every failed task of a run that isn't canceled (the Workers screen's "Retry all failed")."""
    ids = [r[0] for r in svc.db.conn.execute(
        "SELECT t.id FROM tasks t JOIN runs r ON r.id = t.run_id WHERE t.status='failed' AND r.status != 'canceled'")]
    for tid in ids:
        retry_task(svc, tid)
    return len(ids)


def workers_board(svc) -> list[dict]:
    """Every active task with what it is doing right now (last event) — the Workers screen."""
    conn = svc.db.conn
    tasks = rows(conn.execute(
        """SELECT t.id, t.run_id, t.role, t.title, t.status, t.question, t.error, t.attempt, t.heartbeat_at, t.updated_at,
                  t.input, t.routed, r.goal, r.persona, r.kind FROM tasks t JOIN runs r ON r.id=t.run_id
           WHERE t.status IN ('queued','running','awaiting_input','failed') OR t.updated_at >= ?
           ORDER BY t.updated_at DESC LIMIT 60""", (_ts(-3600),)).fetchall())
    for t in tasks:
        ev = conn.execute("SELECT message, type, created_at FROM events WHERE task_id=? ORDER BY id DESC LIMIT 1", (t["id"],)).fetchone()
        t["last_event"] = dict(ev) if ev else None
        try:
            inp = json.loads(t.pop("input") or "{}")
        except ValueError:
            inp = {}
        persona = t.get("persona") or ""
        t["specialist"] = inp.get("specialist") or (persona[1:] if persona.startswith("@") and t["role"] != "verifier" else "")
        t["outputs"] = inp.get("outputs") or []
    return tasks


def inbox(svc) -> list[dict]:
    """Everything waiting on you, newest first: worker questions and tool approvals, spec approvals, reports held for
    you, council board confirms, and board cards waiting on you (Mission control's Inbox)."""
    conn = svc.db.conn
    items = []
    for t in rows(conn.execute(
            """SELECT t.id, t.run_id, t.role, t.title, t.question, t.updated_at, r.goal, r.kind FROM tasks t
               JOIN runs r ON r.id=t.run_id WHERE t.status='awaiting_input' AND r.status NOT IN ('done','failed','canceled')
               ORDER BY t.updated_at DESC LIMIT 50""").fetchall()):
        kind = "approve_tool" if (t["question"] or "").startswith("Approve") else "council_board" \
            if t["role"] == "council" else "question"
        items.append({"key": f"task:{t['id']}:{kind}", "kind": kind, "run_id": t["run_id"], "task_id": t["id"],
                      "title": t["title"], "goal": t["goal"],
                      "run_kind": t["kind"], "text": t["question"] or "", "at": t["updated_at"]})
    for a in rows(conn.execute(
            """SELECT a.id, a.run_id, a.kind, a.request, a.created_at, r.goal, r.kind AS run_kind FROM approvals a
               JOIN runs r ON r.id=a.run_id WHERE a.decision IS NULL AND r.status NOT IN ('done','failed','canceled')
               ORDER BY a.created_at DESC LIMIT 50""").fetchall(), ("request",)):
        req = a["request"] or {}
        text = ("Approve the plan (spec) for this run, edit it, or say what to change." if a["kind"] == "spec" else
                "The report is held for you: accept it, or say what to change. "
                + "; ".join(i.get("detail", "") for i in (req.get("issues") or [])[:3]))
        items.append({"key": f"apr:{a['id']}", "kind": "approve_spec" if a["kind"] == "spec" else "accept_report",
                      "run_id": a["run_id"],
                      "task_id": None, "title": a["goal"][:120], "goal": a["goal"], "run_kind": a["run_kind"],
                      "text": text[:600], "spec_md": req.get("spec_md", "")[:4000], "at": a["created_at"]})
    try:
        for c in svc.board.waiting_on_owner()[:30]:
            items.append({"key": f"card:{c['id']}", "kind": "board", "run_id": None, "task_id": None, "card_id": c["id"],
                          "title": c["title"],
                          "goal": c.get("brief", "")[:200], "run_kind": "board", "text": "A board card is waiting on you.",
                          "at": c.get("updated_at", "")})
    except Exception:  # noqa: BLE001 - a board problem must not hide the run questions
        pass
    return sorted(items, key=lambda i: i["at"] or "", reverse=True)
