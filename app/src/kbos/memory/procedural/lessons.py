"""Saved lessons and objectives (M27): the self-upgrade loop, made safe.

A **lesson** is a standing rule from the owner for the agents in its scope (`all`, `role:writer`, `team:seo-team`,
`specialist:code-reviewer`). Active lessons are added to every matching worker's instructions (context/compiler.py),
before KBOS's own rules, so the rules still win. Each use is counted and the ids land in the run's context manifest.

Where they come from: you (`kbos lesson add`), your revise feedback (`kbos revise --keep`, "Keep as a lesson"), or
KBOS: when the same kind of issue keeps coming back (a judge or verifier flag in `propose_after` runs), it *proposes*
a lesson. A proposed lesson is never used until you approve it — the agent compounds what you approved, not whatever
happened to work. Retiring a lesson is the rollback: it stops being used and keeps its history.

An **objective** is a standing goal (`kbos goal add`): the director plans with it, Today and the daily log show it.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from ...storage import new_id, now, row, rows

SCOPE = re.compile(r"^(all|role:[a-z]+|team:[a-z0-9\-]+|specialist:[a-z0-9\-]+)$")
STALE_DAYS = 30


class LessonError(ValueError):
    pass


def norm_scope(scope: str) -> str:
    s = (scope or "all").strip().lower()
    if s in ("researcher", "coder", "analyst", "writer", "verifier", "director", "loop", "council", "chat"):
        s = f"role:{s}"
    if s.startswith("@"):
        s = f"specialist:{s[1:]}"
    if not SCOPE.match(s):
        raise LessonError('scope is "all", a role (writer), "team:<key>" or "specialist:<slug>"')
    return s


def add(conn, text: str, scope: str = "all", *, kind: str = "lesson", status: str = "active", source: str = "you",
        run_id: str | None = None, evidence: dict | None = None, supporting_episodes: list[str] | None = None,
        test: str | None = None, applies_when: str | None = None, exceptions: str | None = None) -> dict:
    text = " ".join(str(text or "").split())
    if len(text) < 4:
        raise LessonError("say the lesson in a sentence")
    if len(text) > 400:
        raise LessonError("keep a lesson under 400 characters: one rule, said plainly")
    scope = "all" if kind == "objective" else norm_scope(scope)
    dup = conn.execute("SELECT id FROM lessons WHERE kind=? AND scope=? AND lower(text)=lower(?) AND status!='retired'",
                       (kind, scope, text)).fetchone()
    if dup:
        return get(conn, dup[0])
    lid = new_id("goal" if kind == "objective" else "les")
    conn.execute("INSERT INTO lessons (id, kind, scope, text, status, source, run_id, evidence, supporting_episodes, test, "
                 "applies_when, exceptions, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (lid, kind, scope, text, status, source, run_id, json.dumps(evidence) if evidence else None,
                  json.dumps(list(dict.fromkeys(supporting_episodes or []))), test, applies_when, exceptions, now()))
    return get(conn, lid)


LISTS = ("supporting_episodes", "counterevidence")


def get(conn, lid: str) -> dict | None:
    d = row(conn.execute("SELECT * FROM lessons WHERE id=?", (lid,)).fetchone())
    if d:
        for k in LISTS:
            d[k] = json.loads(d.get(k) or "[]")
    return d


def promotion_problems(lesson: dict) -> list[str]:
    """Why a lesson KBOS proposed may not become trusted yet (07-validate). Lessons you wrote yourself need none of
    this: you are the authority. Neither do rules an AI tool relayed for you (source `mcp:<tool>`, M74): they wait
    for your approval and nothing else. Your approval is still the last step; this is what has to be true before it."""
    if lesson["kind"] != "lesson" or lesson["source"] == "you" or str(lesson["source"] or "").startswith("mcp:"):
        return []
    out = []
    if not lesson.get("supporting_episodes"):
        out.append("no supporting episode: nothing shows this happened")
    if not (lesson.get("test") or "").strip():
        out.append("no test: say what would show the lesson is wrong")
    if lesson.get("counterevidence"):
        out.append(f"{len(lesson['counterevidence'])} episode(s) contradict it: look at them first")
    return out


def score_use(conn, lesson_ids: list[str], episode_id: str, good: bool) -> list[str]:
    """After an attempt that used these lessons ends: a good outcome supports them, a bad one counts against them.
    Three bad outcomes in a row put a lesson up for retirement in the weekly review. Returns ids now up for retirement."""
    flagged = []
    for lid in dict.fromkeys(lesson_ids or []):
        les = get(conn, lid)
        if not les or les["status"] != "active":
            continue
        key = "supporting_episodes" if good else "counterevidence"
        items = list(dict.fromkeys([*les[key], episode_id]))[-50:]
        streak = 0 if good else (les["bad_streak"] or 0) + 1
        conn.execute(f"UPDATE lessons SET {key}=?, bad_streak=? WHERE id=?", (json.dumps(items), streak, lid))
        if streak == RETIRE_AFTER:
            flagged.append(lid)
    return flagged


RETIRE_AFTER = 3


def listing(conn, kind: str = "lesson", status: str | None = None) -> list[dict]:
    q, p = "SELECT * FROM lessons WHERE kind=?", [kind]
    if status:
        q, p = q + " AND status=?", p + [status]
    return rows(conn.execute(q + " ORDER BY created_at DESC", p).fetchall())


def set_status(conn, lid: str, status: str, text: str | None = None, test: str | None = None) -> dict:
    if status not in ("active", "proposed", "retired", "done"):
        raise LessonError("status is active, proposed, retired or done")
    les = get(conn, lid)
    if not les:
        raise LessonError(f"no lesson {lid}")
    if test is not None:
        conn.execute("UPDATE lessons SET test=? WHERE id=?", (" ".join(test.split())[:300] or None, lid))
        les["test"] = test
    if status == "active" and les["status"] == "proposed":
        problems = promotion_problems(les)
        if problems:
            raise LessonError("not yet: " + "; ".join(problems))
    if text is not None:
        conn.execute("UPDATE lessons SET text=? WHERE id=?", (" ".join(text.split())[:400], lid))
    conn.execute("UPDATE lessons SET status=?, reviewed_at=? WHERE id=?", (status, now(), lid))
    return get(conn, lid)


def scopes_for(role: str, team: str = "", specialist: str = "") -> list[str]:
    out = ["all", f"role:{role}"]
    if team:
        out.append(f"team:{team}")
    if specialist:
        out.append(f"specialist:{specialist.lstrip('@')}")
    return out


def _mentions(condition: str, task: str) -> bool:
    """The task touches this condition: at least half its key words (by stem) appear in the task."""
    from ...knowledge.search import key_terms
    from ..retrieval.recall import _hits
    terms = key_terms(condition or "")
    return bool(terms) and _hits(terms, task) * 2 >= len(terms)


def skip_reason(lesson: dict, task: str) -> str:
    """Why a lesson in scope still doesn't apply to this task (M32): its exception matches, or it only applies when
    something the task doesn't mention. "" when it applies, and always when there's no task text to check."""
    if not task:
        return ""
    if (lesson.get("exceptions") or "").strip() and _mentions(lesson["exceptions"], task):
        return "exception"
    if (lesson.get("applies_when") or "").strip() and not _mentions(lesson["applies_when"], task):
        return "not_applicable"
    return ""


def for_task(conn, settings, role: str, team: str = "", specialist: str = "", task: str = "",
             skipped: list[dict] | None = None) -> list[dict]:
    """Active lessons that apply to this worker: the most specific scope first, then most used, then newest; capped.
    task: the request, checked against each lesson's applies_when / exceptions; `skipped` collects {id, reason}."""
    if not settings.lessons.enabled:
        return []
    scopes = scopes_for(role, team, specialist)
    found = []
    for x in rows(conn.execute(
            f"SELECT * FROM lessons WHERE kind='lesson' AND status='active' AND scope IN ({','.join('?' * len(scopes))})",
            scopes).fetchall()):
        why = skip_reason(x, task)
        if why:
            if skipped is not None:
                skipped.append({"id": x["id"], "reason": why})
            continue
        found.append(x)
    rank = {s: i for i, s in enumerate(reversed(scopes))}           # team / specialist before role before all
    found.sort(key=lambda x: x["created_at"], reverse=True)          # newest first …
    found.sort(key=lambda x: (rank.get(x["scope"], 9), -(x["uses"] or 0)))   # … within most specific, most used
    out, size = [], 0
    for item in found:
        if len(out) >= settings.lessons.max_in_prompt or size + len(item["text"]) > settings.lessons.max_chars:
            break
        out.append(item)
        size += len(item["text"])
    return out


def block(items: list[dict]) -> str:
    if not items:
        return ""
    return ("# Lessons from the owner\nStanding rules the owner taught you from past work. Follow them unless they "
            "conflict with KBOS's own rules, which always come first.\n" + "\n".join(f"- {i['text']}" for i in items))


def mark_used(conn, ids: list[str]) -> None:
    if ids:
        conn.execute(f"UPDATE lessons SET uses=uses+1, last_used=? WHERE id IN ({','.join('?' * len(ids))})",
                     (now(), *ids))


def objectives(conn) -> list[dict]:
    return rows(conn.execute("SELECT * FROM lessons WHERE kind='objective' AND status='active' "
                             "ORDER BY created_at").fetchall())


def objectives_block(conn) -> str:
    items = objectives(conn)
    return ("# The owner's current objectives\nPlan toward these when the goal touches them; never invent progress.\n"
            + "\n".join(f"- {o['text']}" for o in items)) if items else ""


def to_review(conn) -> list[dict]:
    """The weekly review: lessons KBOS proposed, plus active ones nobody has used in STALE_DAYS."""
    stale = (datetime.now(timezone.utc) - timedelta(days=STALE_DAYS)).isoformat(timespec="seconds")
    out = rows(conn.execute(
        "SELECT * FROM lessons WHERE kind='lesson' AND (status='proposed' OR (status='active' AND "
        "(COALESCE(last_used, created_at) < ? OR bad_streak >= ?))) ORDER BY status DESC, bad_streak DESC, created_at DESC",
        (stale, RETIRE_AFTER)).fetchall())
    for d in out:
        for k in LISTS:
            d[k] = json.loads(d.get(k) or "[]")
        d["retire_suggested"] = (d.get("bad_streak") or 0) >= RETIRE_AFTER
        d["problems"] = promotion_problems(d) if d["status"] == "proposed" else []
    return out


# ---------------- proposals: issues that keep coming back ----------------

def _key(detail: str) -> str:
    """A rough fingerprint of an issue: its words without numbers or citation ids."""
    words = re.findall(r"[a-z]{4,}", re.sub(r"\[[SM]\d+\]", "", detail.lower()))
    return " ".join(sorted(set(words))[:8])


def note_issues(conn, settings, scope: str, issues: list[dict], run_id: str, source: str,
                episode_id: str | None = None) -> list[dict]:
    """Record a run's issues; when the same kind recurs in `propose_after` different runs of one scope, propose a lesson.
    Returns any lessons proposed now."""
    proposed = []
    for issue in issues or []:
        kind, detail = str(issue.get("type", "issue")), str(issue.get("detail") or issue.get("what") or "")
        if kind in ("citation",) or not detail:          # citation slips are fixed by the verifier, not taught
            continue
        fp = f"{scope}|{kind}|{_key(detail)}"[:300]
        hit = conn.execute("SELECT runs, examples, episodes FROM lesson_signals WHERE fingerprint=?", (fp,)).fetchone()
        seen = ({"runs": json.loads(hit[0]), "examples": json.loads(hit[1]), "episodes": json.loads(hit[2] or "[]")}
                if hit else {"runs": [], "examples": [], "episodes": []})
        if run_id in seen["runs"]:
            continue
        seen["runs"].append(run_id)
        seen["examples"] = (seen["examples"] + [detail[:200]])[-3:]
        if episode_id:
            seen["episodes"].append(episode_id)
        conn.execute("INSERT INTO lesson_signals (fingerprint, runs, examples, updated_at, episodes) VALUES (?,?,?,?,?) "
                     "ON CONFLICT(fingerprint) DO UPDATE SET runs=excluded.runs, examples=excluded.examples, "
                     "updated_at=excluded.updated_at, episodes=excluded.episodes",
                     (fp, json.dumps(seen["runs"]), json.dumps(seen["examples"]), now(), json.dumps(seen["episodes"])))
        if len(seen["runs"]) == settings.lessons.propose_after:
            text = f"Avoid this recurring {kind.replace('_', ' ')} problem: {seen['examples'][-1][:250]}"
            proposed.append(add(conn, text, scope, status="proposed", source=source, run_id=run_id,
                                evidence={"runs": seen["runs"], "examples": seen["examples"]},
                                supporting_episodes=seen["episodes"],
                                test=f"The next {settings.lessons.propose_after} attempts in {scope} no longer show this "
                                     f"{kind.replace('_', ' ')} problem."))
    return proposed
