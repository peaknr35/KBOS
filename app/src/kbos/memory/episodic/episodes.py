"""Episodes: what actually happened (M29). One append-only row per attempt: the task, what was used, what code
observed, your feedback in your own words, and the agent's interpretation kept apart as a guess.

Episodes are evidence, never instructions and never facts: lessons cite them (procedural/lessons.py), attribution
reads them (metamemory/attribution.py), and retrieval can bring back "last time this went wrong because …".
Written by code at the end of an answer's feedback, a run, a loop, a council or a revise: no model call."""

from __future__ import annotations

import json
import sqlite3

from ...knowledge.search import key_terms
from ...storage import activity, new_id, now, row, rows

KINDS = ("answer", "run", "loop", "council", "revise")
OUTCOMES = ("good", "bad", "passed", "failed", "partial", "unknown")
GOOD = ("good", "passed")
BAD = ("bad", "failed")
FIELDS = ("actions", "observed")


class EpisodeError(ValueError):
    pass


def _out(r) -> dict | None:
    d = row(r)
    if d:
        for k in FIELDS:
            d[k] = json.loads(d.get(k) or "{}")
    return d


def record(conn: sqlite3.Connection, kind: str, task: str, outcome: str, *, ref: str | None = None,
           scope: str = "global", actions: dict | None = None, observed: dict | None = None,
           feedback: str | None = None, inference: str | None = None) -> dict:
    """Append one episode. `feedback` is stored exactly as given; `inference` is the agent's guess, labelled as such."""
    if kind not in KINDS:
        raise EpisodeError(f"episode kind is one of {', '.join(KINDS)}")
    if outcome not in OUTCOMES:
        raise EpisodeError(f"outcome is one of {', '.join(OUTCOMES)}")
    task = str(task or "").strip()
    if not task:
        raise EpisodeError("an episode needs its task")
    eid = new_id("ep")
    conn.execute("INSERT INTO episodes (id, kind, task, ref, scope, actions, outcome, observed, feedback, inference, created_at) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (eid, kind, task[:2000], ref, scope or "global", json.dumps(actions or {}, default=str), outcome,
                  json.dumps(observed or {}, default=str), feedback, inference, now()))
    activity(conn, "episode", f"{kind} · {outcome}: {task[:80]}", {"episode": eid, "ref": ref})
    return get(conn, eid)


def get(conn: sqlite3.Connection, episode_id: str) -> dict | None:
    return _out(conn.execute("SELECT * FROM episodes WHERE id=?", (episode_id,)).fetchone())


def listing(conn: sqlite3.Connection, kind: str | None = None, outcome: str | None = None, limit: int = 50) -> list[dict]:
    where, args = [], []
    if kind:
        where.append("kind=?")
        args.append(kind)
    if outcome:
        where.append("outcome=?")
        args.append(outcome)
    sql = "SELECT * FROM episodes" + (f" WHERE {' AND '.join(where)}" if where else "") + " ORDER BY created_at DESC LIMIT ?"
    return [_out(r) for r in conn.execute(sql, (*args, limit)).fetchall()]


def for_ref(conn: sqlite3.Connection, ref: str) -> list[dict]:
    return [_out(r) for r in conn.execute("SELECT * FROM episodes WHERE ref=? ORDER BY created_at", (ref,)).fetchall()]


def set_attribution(conn: sqlite3.Connection, episode_id: str, layer: str) -> None:
    """The one field written after the fact, and only once (the table's trigger refuses a second write)."""
    conn.execute("UPDATE episodes SET attribution=? WHERE id=? AND attribution IS NULL", (layer, episode_id))


def for_task(conn: sqlite3.Connection, task: str, scope: str = "global", limit: int = 3, window: int = 500) -> list[dict]:
    """Past episodes like this task (shared key terms), in `global` + this scope, newest first. Bad ones first: what
    went wrong last time is what a new attempt most needs to know."""
    terms = set(key_terms(task))
    if not terms:
        return []
    scopes = tuple(dict.fromkeys(("global", scope or "global")))
    cands = rows(conn.execute(f"SELECT * FROM episodes WHERE scope IN ({','.join('?' * len(scopes))}) "
                              "ORDER BY created_at DESC LIMIT ?", (*scopes, window)).fetchall())
    scored = []
    for e in cands:
        overlap = len(terms & set(key_terms(e["task"])))
        if overlap >= max(1, min(2, len(terms) // 2)):
            scored.append((e["outcome"] not in BAD, -overlap, e))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [_out_dict(e) for _, _, e in scored[:limit]]


def _out_dict(d: dict) -> dict:
    for k in FIELDS:
        if isinstance(d.get(k), str):
            d[k] = json.loads(d[k] or "{}")
    return d


def strip_memory(conn: sqlite3.Connection, memory_id: str) -> int:
    """Purge cascade: a forgotten memory's id leaves every episode's `actions` (the record of what happened stays)."""
    n = 0
    for r in conn.execute("SELECT id, actions FROM episodes WHERE actions LIKE ?", (f"%{memory_id}%",)).fetchall():
        a = json.loads(r[1] or "{}")
        changed = False
        for k, v in list(a.items()):
            if isinstance(v, list) and memory_id in v:
                a[k] = [x for x in v if x != memory_id]
                changed = True
        if changed:
            conn.execute("UPDATE episodes SET actions=? WHERE id=?", (json.dumps(a), r[0]))
            n += 1
    return n


def run_lesson_ids(svc, run_id: str) -> list[str]:
    """Lessons that shaped a run: from every task's context manifest (context/compiler.py)."""
    ids: list[str] = []
    for art in svc.artifacts.for_run(run_id, "manifest"):
        try:
            ids += list(svc.artifacts.read_json(art["id"]).get("lesson_ids") or [])
        except Exception:  # noqa: BLE001 - an unreadable manifest just contributes nothing
            continue
    return list(dict.fromkeys(ids))


def record_run(svc, run: dict, kind: str, passed: bool | None, issues: list[dict] | None = None,
               observed: dict | None = None) -> dict:
    """The episode for a finished run, loop or council, written by code from what the verifier / judge saw. The
    lessons that shaped it are scored by the outcome (procedural/lessons.score_use)."""
    from ..procedural import lessons
    conn = svc.db.conn
    lesson_ids = run_lesson_ids(svc, run["id"])
    outcome = "unknown" if passed is None else ("passed" if passed else "failed")
    ep = record(conn, kind, run.get("goal") or run["id"], outcome, ref=run["id"],
                actions={"lesson_ids": lesson_ids, "provider": run.get("provider"), "model": run.get("model")},
                observed={"issues": [{"type": i.get("type"), "detail": str(i.get("detail") or i.get("what") or "")[:300]}
                                     for i in (issues or [])][:20], **(observed or {})})
    if passed is not None and lesson_ids:
        flagged = lessons.score_use(conn, lesson_ids, ep["id"], good=bool(passed))
        if flagged:
            activity(conn, "lesson", f"{len(flagged)} lesson(s) failed 3 times in a row: up for retirement in your review",
                     {"lessons": flagged})
    return ep


def stats(conn: sqlite3.Connection, days: int = 30) -> dict:
    """Outcome counts and the attribution of bad ones, for the daily log, doctor and evals."""
    since = f"-{int(days)} days"
    out = {"by_outcome": {}, "by_attribution": {}}
    for o, n in conn.execute("SELECT outcome, COUNT(*) FROM episodes WHERE created_at >= datetime('now', ?) GROUP BY outcome", (since,)):
        out["by_outcome"][o] = n
    for a, n in conn.execute("SELECT COALESCE(attribution, 'not_attributed'), COUNT(*) FROM episodes WHERE outcome IN ('bad','failed') "
                             "AND created_at >= datetime('now', ?) GROUP BY 1", (since,)):
        out["by_attribution"][a] = n
    bad = conn.execute("SELECT task, feedback FROM episodes WHERE outcome IN ('bad','failed') AND created_at >= datetime('now', ?)",
                       (since,)).fetchall()
    out["edit_chars"] = sum(len(r["feedback"] or "") for r in bad)        # how much you had to correct, in characters
    seen: dict[str, int] = {}
    for r in bad:                                                          # the same task going wrong again
        key = " ".join(sorted(set(key_terms(r["task"]))))[:120]
        seen[key] = seen.get(key, 0) + 1
    out["repeated_errors"] = sum(n - 1 for n in seen.values() if n > 1)
    good = sum(out["by_outcome"].get(o, 0) for o in GOOD)
    total = good + sum(out["by_outcome"].get(o, 0) for o in BAD)
    out["success_rate"] = round(good / total, 3) if total else None
    return out
