"""Skills from repeated success (M38): the promote step of the learning loop.

Lessons are learned from failures (lessons.py). Skills are learned from success: when the same shape of work has
passed three independent times (one is a one-off, three is structure), KBOS proposes a skill, an SOP with when to use
it, its steps, the constraints that always held, what you check and where it came from. It is only used once you
approve it, and every use is counted. Detection is code only (`kbos sleep`); drafting the steps with a model is
optional (`kbos skill propose --draft`).

Independence: runs from the same board card count once, and runs without a card count once per day, so one job
retried or split three ways never looks like a pattern.
"""

from __future__ import annotations

import json

from ...knowledge.search import key_terms
from ...storage import now, row, rows

NEEDED = 3
SIMILAR = 0.5                 # goal-term overlap (Jaccard) for work without a team to count as the same shape
MAX_STEPS_CHARS = 1800


class SkillError(ValueError):
    pass


def _terms(text: str) -> set[str]:
    return set(key_terms(text or ""))


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _independent(records: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in sorted(records, key=lambda x: x["created_at"]):
        key = f"card:{r['card_id']}" if r.get("card_id") else f"day:{r['created_at'][:10]}"
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def shapes(conn) -> list[dict]:
    """Groups of passed work records that look like the same job: {shape, records, independent}."""
    from ..episodic.work import listing
    passed = [r for r in listing(conn, limit=2000) if r["outcome"] == "passed"]
    groups: dict[str, list[dict]] = {}
    loose: list[tuple[set, list[dict], str]] = []
    for r in passed:
        if r["team"]:
            groups.setdefault(f"team:{r['team']}", []).append(r)
            continue
        t = _terms(r["goal"] or r["title"])
        for terms, members, _ in loose:
            if _jaccard(t, terms) >= SIMILAR:
                members.append(r)
                terms |= t
                break
        else:
            loose.append((set(t), [r], r["deliverable_kind"]))
    for terms, members, kind in loose:
        common = set.intersection(*(_terms(m["goal"] or m["title"]) for m in members)) or terms
        groups[f"{kind}:{' '.join(sorted(common)[:6])}"] = members
    return [{"shape": k, "records": v, "independent": _independent(v)} for k, v in groups.items()]


def _skeleton(shape: str, recs: list[dict]) -> str:
    """The SOP from factory/templates/sop.md, filled by code from the runs that earned it."""
    rubrics = sorted({v["rubric"] for r in recs for v in r["verdicts"] if v["passed"]})
    done = [r["done_when"] for r in recs if r["done_when"]]
    files = sorted({f for r in recs for f in r["files"]})
    what = shape.split(":", 1)[1] if ":" in shape else shape
    steps = [f"Start from how it was done before: {', '.join(r['title'] for r in recs[:3])}."]
    if files:
        steps.append(f"Deliver the same files: {', '.join(files[:8])}.")
    steps.append("Check the result against the done-when before handing it over.")
    return "\n".join([
        f"# SOP — {recs[-1]['title'][:80]}", "",
        "## When to use this",
        f"Work shaped like: {what} ({'the ' + shape[5:] + ' team' if shape.startswith('team:') else recs[-1]['deliverable_kind']}).", "",
        "## Steps", *[f"{i}. {s}" for i, s in enumerate(steps, 1)], "",
        "## Constraints that always hold",
        *(f"- Passes the {r} rubric." for r in rubrics), *(["- (no rubrics were applied)"] if not rubrics else []), "",
        "## What the human checks",
        f"- {done[-1]}" if done else "- That the deliverable answers the brief.", "",
        "## Provenance",
        f"Earned by these {len(recs)} independent passed runs: {', '.join(r['run_id'] for r in recs)}. Edit this SOP freely;",
        "if it and those runs ever disagree, reflect (`kbos reflect`) and reconcile.",
    ])


def get(conn, skill_id: str) -> dict | None:
    r = row(conn.execute("SELECT s.id, s.name, s.description, p.shape, p.from_runs, p.status, p.uses, p.last_used_at, "
                         "p.created_at FROM skills s JOIN skill_promotions p ON p.skill_id=s.id WHERE s.id=?", (skill_id,)).fetchone())
    if not r:
        return None
    r["from_runs"] = json.loads(r["from_runs"] or "[]")
    v = conn.execute("SELECT version, body, approved FROM skill_versions WHERE skill_id=? ORDER BY version DESC LIMIT 1",
                     (skill_id,)).fetchone()
    r.update({"version": v[0], "body": v[1], "approved": bool(v[2])} if v else {"version": 0, "body": "", "approved": False})
    return r


def listing(conn, status: str | None = None) -> list[dict]:
    q, p = "SELECT skill_id FROM skill_promotions", []
    if status:
        q, p = q + " WHERE status=?", [status]
    return [get(conn, r[0]) for r in conn.execute(q + " ORDER BY created_at DESC", p).fetchall()]


def to_review(conn) -> list[dict]:
    return listing(conn, "proposed")


def propose(svc, draft: str | None = None) -> list[dict]:
    """Every shape with NEEDED independent passes and no skill yet becomes a proposed skill. `draft`: optional
    model-written steps (see draft_steps); by default the steps are filled by code from the runs."""
    conn, made = svc.db.conn, []
    taken = {r[0] for r in conn.execute("SELECT shape FROM skill_promotions")}
    for g in shapes(conn):
        if g["shape"] in taken or len(g["independent"]) < NEEDED:
            continue
        recs = g["independent"][-NEEDED:]
        body = _skeleton(g["shape"], recs)
        name = f"{recs[-1]['title'][:70]} ({g['shape'][:40]})"
        sk = svc.memory.save_skill(name, body, description=f"Promoted from {len(recs)} passed runs", approved=False)
        conn.execute("INSERT INTO skill_promotions (skill_id, shape, from_runs, status, created_at) VALUES (?,?,?,?,?)",
                     (sk["skill_id"], g["shape"], json.dumps([r["run_id"] for r in recs]), "proposed", now()))
        made.append(get(conn, sk["skill_id"]))
    return made


def approve(conn, skill_id: str) -> dict:
    s = get(conn, skill_id)
    if not s:
        raise SkillError(f"no promoted skill {skill_id}")
    conn.execute("UPDATE skill_versions SET approved=1 WHERE skill_id=? AND version=?", (skill_id, s["version"]))
    conn.execute("UPDATE skill_promotions SET status='active', decided_at=? WHERE skill_id=?", (now(), skill_id))
    return get(conn, skill_id)


def retire(conn, skill_id: str) -> dict:
    if not get(conn, skill_id):
        raise SkillError(f"no promoted skill {skill_id}")
    conn.execute("UPDATE skill_versions SET approved=0 WHERE skill_id=?", (skill_id,))
    conn.execute("UPDATE skill_promotions SET status='retired', decided_at=? WHERE skill_id=?", (now(), skill_id))
    return get(conn, skill_id)


def edit(svc, skill_id: str, body: str) -> dict:
    """A new version with your wording. It waits for approval again (approve it to use it)."""
    s = get(svc.db.conn, skill_id)
    if not s:
        raise SkillError(f"no promoted skill {skill_id}")
    if len(body.strip()) < 20:
        raise SkillError("write the SOP, not a placeholder")
    svc.memory.save_skill(s["name"], body.strip(), approved=False)
    svc.db.conn.execute("UPDATE skill_promotions SET status='proposed' WHERE skill_id=?", (skill_id,))
    return get(svc.db.conn, skill_id)


def for_run(conn, run: dict, task: str = "", record_use: bool = True) -> list[dict]:
    """Approved skills that fit this run: the same team, or a goal that overlaps the skill's shape."""
    from ...runtime.teams import team_of
    team, goal = team_of(run or {}), _terms(f"{(run or {}).get('goal') or ''} {task}")
    out = []
    for r in rows(conn.execute("SELECT skill_id, shape FROM skill_promotions WHERE status='active'").fetchall()):
        kind, _, rest = r["shape"].partition(":")
        fits = (kind == "team" and rest == team) or (kind != "team" and _jaccard(set(rest.split()), goal) >= SIMILAR / 2
                                                     and len(set(rest.split()) & goal) >= 2)
        if fits:
            s = get(conn, r["skill_id"])
            if s and s["approved"]:
                out.append(s)
    if record_use and out:
        conn.executemany("UPDATE skill_promotions SET uses=uses+1, last_used_at=? WHERE skill_id=?",
                         [(now(), s["id"]) for s in out])
    return out


def block(skills: list[dict]) -> str:
    if not skills:
        return ""
    return "# Skills you approved for this kind of work (follow them unless the task says otherwise)\n" + "\n\n".join(
        s["body"][:MAX_STEPS_CHARS] for s in skills)


async def draft_steps(svc, skill_id: str, provider: str | None = None) -> dict:
    """Optional: ask a model to rewrite the Steps from the three deliverables. A new version, still unapproved."""
    from ...providers.base import ChatRequest
    from ..episodic.work import get as work_get
    s = get(svc.db.conn, skill_id)
    if not s:
        raise SkillError(f"no promoted skill {skill_id}")
    excerpts = []
    for rid in s["from_runs"]:
        w = work_get(svc.db.conn, rid)
        if w:
            excerpts.append(f"## {w['title']} (done when: {w['done_when'] or '—'})\n{w['brief'][:800]}")
    llm = svc.provider(provider)
    out = await llm.complete(ChatRequest(system="You turn three finished, approved pieces of work into one reusable "
                                                "procedure. Write only numbered steps, plain and short, nothing invented.",
                                         messages=[{"role": "user", "content": "\n\n".join(excerpts)}], max_tokens=700,
                                         temperature=0.2))
    body = s["body"]
    head, sep, tail = body.partition("## Steps")
    if sep:
        after = tail.split("\n## ", 1)
        body = head + "## Steps\n" + out.text.strip() + "\n\n## " + (after[1] if len(after) > 1 else "")
    return edit(svc, skill_id, body)
