"""The decision log (M52): narrow decisions KBOS makes on its own, and what you did afterwards.

Every chat-intent call (chat / learn / mine) and every memory-gate admission is written here with its input
(PII-masked, cut short), the label, who decided (rules, judge, model) and later an outcome from your own actions:
- intent: you pressed "Search my notes" after a plain answer → wrong (should have been `mine`); 👍 on the answer → right;
- memory gate: you approved a proposed memory → right; you forgot it while it was still proposed → wrong.
These labelled rows are what `kbos lab tasks` uses to check a small model against the rules (lab/small.py).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..storage import new_id, now, rows

TASKS = ("intent", "memory_gate")
MAX_INPUT = 400


def _clean(text: str) -> str | None:
    from ..logging_setup import looks_secret
    from ..privacy import Masker
    t = (text or "").strip()
    if not t or looks_secret(t):
        return None                     # secrets never become training data
    return Masker().mask(t)[:MAX_INPUT]


def record(conn, task: str, text: str, label: str, source: str = "rules", ref: str | None = None) -> str | None:
    t = _clean(text)
    if t is None:
        return None
    jid = new_id("jdg")
    try:
        conn.execute("INSERT INTO judgments (id, task, input, label, source, ref, created_at) VALUES (?,?,?,?,?,?,?)",
                     (jid, task, t, label, source, ref, now()))
    except Exception:  # noqa: BLE001 - before migration 0027: decisions still work, they just aren't logged
        return None
    return jid


def mark(conn, *, ref: str | None = None, task: str | None = None, text: str | None = None, right: bool,
         correct_label: str | None = None, within_hours: int = 6) -> int:
    """Set the outcome of the newest unlabelled matching decision(s): by ref, or by task + the same input recently."""
    try:
        if ref:
            return conn.execute("UPDATE judgments SET outcome=?, correct_label=?, updated_at=? WHERE ref=? AND outcome IS NULL",
                                ("right" if right else "wrong", correct_label, now(), ref)).rowcount
        t = _clean(text or "")
        if not (task and t):
            return 0
        since = (datetime.now(timezone.utc) - timedelta(hours=within_hours)).isoformat(timespec="seconds")
        r = conn.execute("SELECT id FROM judgments WHERE task=? AND input=? AND outcome IS NULL AND created_at >= ? "
                         "ORDER BY created_at DESC LIMIT 1", (task, t, since)).fetchone()
        if not r:
            return 0
        return conn.execute("UPDATE judgments SET outcome=?, correct_label=?, updated_at=? WHERE id=?",
                            ("right" if right else "wrong", correct_label, now(), r[0])).rowcount
    except Exception:  # noqa: BLE001 - before migration 0027
        return 0


def labelled(conn, task: str) -> list[dict]:
    """Decisions with an outcome, each with its true label (the label if right, the correction if wrong)."""
    try:
        items = rows(conn.execute("SELECT * FROM judgments WHERE task=? AND outcome IS NOT NULL ORDER BY created_at", (task,)).fetchall())
    except Exception:  # noqa: BLE001
        return []
    for i in items:
        i["truth"] = i["label"] if i["outcome"] == "right" else (i["correct_label"] or "")
    return [i for i in items if i["truth"]]


def counts(conn) -> dict[str, dict]:
    out = {}
    for t in TASKS:
        try:
            total, done = conn.execute("SELECT COUNT(*), COUNT(outcome) FROM judgments WHERE task=?", (t,)).fetchone()
        except Exception:  # noqa: BLE001
            total = done = 0
        out[t] = {"decisions": total, "labelled": done}
    return out
