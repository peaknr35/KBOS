"""The mistake log (M54): every agent output you corrected or rejected, in one place, with the fix attached.

Rows are written for you at the moments you already react (a rejected report, a revise, 👎 with a correction, a
rejected claim, "less of this"); `kbos failures add` is for the rest, including the bad ones (severity 4-5).
`promote` turns a mistake seen twice, or one of severity 4+, into a proposed lesson (you approve it as today) plus a
draft eval case in data/rules/ that replays the real input. Text is secret- and PII-masked before it is stored.
The log is yours: it stays in this database, your backups and your export, and is never sold or shared.
"""

from __future__ import annotations

import logging
from pathlib import Path

import yaml

from ...storage import now, rows
from ...storage.db import DBOperationalError

log = logging.getLogger(__name__)

SEVERITY = {1: "cosmetic", 2: "wrong but caught before anyone saw it", 3: "reached a person or system",
            4: "money, data or client trust damaged", 5: "irreversible, legal or safety"}
CATEGORIES = ("wrong-fact", "hallucinated-source", "ignored-instruction", "wrong-tool", "unsafe-action",
              "prompt-injection-followed", "leaked-data", "cost-overrun", "incomplete", "bad-format", "other")
REPEAT = 2               # seen this many times → a rule
SEVERE = 4               # or once at this severity


class FailureError(ValueError):
    pass


def _clean(text: str | None, limit: int = 1500) -> str:
    from ...logging_setup import redact
    from ...privacy import Masker
    t = " ".join(str(text or "").split())
    return Masker().mask(redact(t))[:limit] if t else ""


def _key(agent: str, category: str, text: str) -> str:
    from .lessons import _key as words
    return f"{agent}|{category}|{words(text)}"[:300]


def record(conn, task: str, did: str, should: str, *, agent: str = "", category: str = "other", severity: int = 2,
           caught_by: str = "you", fix: str = "", ref: str = "", model: str = "", client: str = "internal",
           key: str | None = None) -> dict | None:
    """Log one mistake. Never raises for the automatic hooks' sake: returns None when the table isn't there yet."""
    if category not in CATEGORIES:
        raise FailureError(f"category is one of: {', '.join(CATEGORIES)}")
    if not 1 <= int(severity) <= 5:
        raise FailureError("severity is 1 to 5")
    task, did, should, fix = _clean(task, 400), _clean(did), _clean(should), _clean(fix)
    if not (task and (did or should)):
        raise FailureError("say the task and what went wrong")
    k = key or _key(agent, category, should or f"{task} {did}")   # no reason given: the same task rejected again repeats
    try:
        cur = conn.execute("INSERT INTO failures (created_at, task, agent, model, category, key, did, should, caught_by, severity, "
                           "fix, ref, client) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (now(), task, agent, model, category, k, did, should, caught_by, int(severity), fix, ref, client))
    except DBOperationalError:          # database from before migration 0031
        return None
    seen = conn.execute("SELECT COUNT(*) FROM failures WHERE key=?", (k,)).fetchone()[0]
    return {"id": cur.lastrowid, "key": k, "seen": seen}


def safe_record(conn, *a, **kw) -> dict | None:
    """For the automatic hooks: logging a mistake must never break the reject / revise / feedback it rides on."""
    try:
        return record(conn, *a, **kw)
    except Exception:  # noqa: BLE001
        log.debug("failure not logged", exc_info=True)
        return None


def listing(conn, open_only: bool = False, limit: int = 100) -> list[dict]:
    q = "SELECT * FROM failures" + (" WHERE rule_id IS NULL" if open_only else "")
    try:
        return rows(conn.execute(q + " ORDER BY severity DESC, created_at DESC LIMIT ?", (limit,)).fetchall())
    except DBOperationalError:
        return []


def ready(conn) -> list[dict]:
    """Keys that should become rules now: seen REPEAT+ times, or once at SEVERE+, and not a rule yet. Cosmetic ones
    (severity 1, e.g. "less of this") are logged but never promoted: the nudge weights already learn from them."""
    try:
        return rows(conn.execute(
            "SELECT key, COUNT(*) n, MAX(severity) sev, GROUP_CONCAT(id) ids FROM failures WHERE rule_id IS NULL "
            "AND key NOT IN (SELECT key FROM failure_rules) GROUP BY key "
            "HAVING (n >= ? AND MAX(severity) >= 2) OR MAX(severity) >= ? ORDER BY sev DESC, n DESC", (REPEAT, SEVERE)).fetchall())
    except DBOperationalError:
        return []


def _scope(agent: str) -> str:
    from .lessons import LessonError, norm_scope
    try:
        return norm_scope(agent.split("|")[0]) if agent else "all"
    except LessonError:
        return "all"


def promote(svc, rules_dir: Path | None = None) -> list[dict]:
    """Each ready key → R-NNN: a proposed lesson (evidence + test, approve it on Today) and a draft eval case that
    replays the real input (data/rules/R-NNN.yaml, `ready: false` until you fill in what it must say)."""
    from . import lessons
    conn = svc.db.conn
    out = []
    folder = rules_dir or (svc.settings.data_dir / "rules")
    for r in ready(conn):
        ids = [int(i) for i in str(r["ids"]).split(",")]
        ex = rows(conn.execute(f"SELECT * FROM failures WHERE id IN ({','.join('?' * len(ids))}) ORDER BY id", ids).fetchall())
        last = ex[-1]
        n = conn.execute("SELECT COUNT(*) FROM failure_rules").fetchone()[0] + 1
        rid = f"R-{n:03d}"
        rule = (last["fix"] or last["should"])[:300]
        text = (f"{rid}: {rule}" if len(rule) >= 4 else
                f"{rid}: before finishing \"{last['task'][:150]}\", check it against what was rejected before ({last['did'][:120]})")
        lesson = lessons.add(conn, text[:400], _scope(last["agent"]), status="proposed", source="failures",
                             evidence={"failures": ids, "examples": [f"did: {e['did'][:160]} / should: {e['should'][:160]}" for e in ex[-3:]]},
                             test=f"Replaying \"{last['task'][:160]}\" no longer does: {last['did'][:160]} (data/rules/{rid}.yaml)")
        case = {"id": f"rule-{rid.lower()}", "area": "rules", "ready": False,
                "description": f"{rid} ({r['n']}x, worst severity {r['sev']}: {SEVERITY[r['sev']]}). Fill in expect, then set ready: true.",
                "input": {"type": "chat", "message": last["task"], "use_web": False},
                "expect": {"contains": [], "not_contains": []},
                "evidence": [{"did": e["did"], "should": e["should"], "fix": e["fix"], "ref": e["ref"]} for e in ex[-3:]]}
        try:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{rid}.yaml").write_text(yaml.safe_dump(case, sort_keys=False, allow_unicode=True), encoding="utf-8")
        except OSError:
            log.warning("could not write the draft eval case for %s", rid)
        conn.execute("INSERT INTO failure_rules (rule_id, key, lesson_id, created_at) VALUES (?,?,?,?)",
                     (rid, r["key"], lesson["id"] if lesson else None, now()))
        conn.execute(f"UPDATE failures SET rule_id=? WHERE id IN ({','.join('?' * len(ids))})", [rid, *ids])
        out.append({"rule_id": rid, "key": r["key"], "seen": r["n"], "severity": r["sev"],
                    "lesson_id": lesson["id"] if lesson else None, "case": str(folder / f"{rid}.yaml")})
    return out


def resolve(conn, key: str, rule_id: str) -> int:
    """You wrote the rule yourself: link the open rows of this key to it."""
    conn.execute("INSERT OR IGNORE INTO failure_rules (rule_id, key, status, created_at) VALUES (?,?, 'active', ?)", (rule_id, key, now()))
    return conn.execute("UPDATE failures SET rule_id=? WHERE key=? AND rule_id IS NULL", (rule_id, key)).rowcount
