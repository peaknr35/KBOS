"""Research that ends in a decision (M35).

An unknown is a research question with a job: it names the decision it affects, the evidence that would answer it,
the cheapest test and a time limit. One that affects no decision waits under "later" (it can't change the next
step). At most MAX_OPEN are open at once, so research doesn't outgrow building. Answering one says proceed, change or
stop, settles (or records) the decision with the finding as its evidence and what would make you revisit it, and
can add the next step to the board with a testable done-when.
"""

from __future__ import annotations

from datetime import date

from ...storage.db import new_id, now, row, rows
from .decisions import Decisions, review_date

MAX_OPEN = 5
CATEGORIES = ("product", "technical", "design")
OUTCOMES = ("proceed", "change", "stop")


class UnknownError(ValueError):
    pass


def get(conn, uid: str) -> dict | None:
    return row(conn.execute("SELECT * FROM unknowns WHERE id=?", (uid,)).fetchone())


def listing(conn, status: str | None = None, scope: str | None = None, limit: int = 50) -> list[dict]:
    q, p = "SELECT * FROM unknowns WHERE 1=1", []
    if status:
        q, p = q + " AND status=?", p + [status]
    if scope:
        q, p = q + " AND scope=?", p + [scope]
    return rows(conn.execute(q + " ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'later' THEN 1 ELSE 2 END, "
                                 "due_on IS NULL, due_on, created_at DESC LIMIT ?", p + [limit]).fetchall())


def overdue(conn, today: str | None = None) -> list[dict]:
    return rows(conn.execute("SELECT * FROM unknowns WHERE status='open' AND due_on IS NOT NULL AND due_on < ? ORDER BY due_on",
                             (today or date.today().isoformat(),)).fetchall())


def add(mem, question: str, *, decision: str = "", category: str = "technical", evidence: str = "", test: str = "",
        due: str | None = None, scope: str = "global") -> dict:
    """`decision`: an existing decision id (dec_…), or the decision in words (a draft decision is opened for it).
    Empty: the unknown waits under "later". `due`: YYYY-MM-DD, or 3d / 2w / 1m from today."""
    conn = mem.db.conn
    question = (question or "").strip()
    if len(question) < 5:
        raise UnknownError("write the question you need answered")
    if category not in CATEGORIES:
        raise UnknownError(f"category is one of {', '.join(CATEGORIES)}")
    try:                                     # every check before anything is written (no orphan draft decision)
        due_on = review_date(due) if due else None
    except ValueError:
        raise UnknownError("due is YYYY-MM-DD, or 3d / 2w / 1m") from None
    decisions = Decisions(mem)
    decision_id, note = None, ""
    if decision.strip().startswith("dec_"):
        if not decisions.get(decision.strip()):
            raise UnknownError(f"no decision {decision.strip()}")
        decision_id = decision.strip()
    elif decision.strip():
        decision_id = decisions.record(decision.strip(), question=question, decided_by="kbos")["id"]
    open_now = conn.execute("SELECT COUNT(*) FROM unknowns WHERE status='open'").fetchone()[0]
    if not decision_id:
        status, note = "later", "affects no decision yet: it can't change your next step"
    elif open_now >= MAX_OPEN:
        status, note = "later", f"{MAX_OPEN} unknowns are already open: answer or park one first"
    else:
        status = "open"
    uid = new_id("unk")
    conn.execute("INSERT INTO unknowns (id, scope, question, category, decision_id, evidence_needed, cheapest_test, due_on, "
                 "status, note, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (uid, scope, question[:500], category, decision_id, evidence.strip()[:500], test.strip()[:500], due_on,
                  status, note, now()))
    return get(conn, uid)


def answer(mem, uid: str, finding: str, outcome: str, *, revisit_when: str = "", next_step: str = "",
           done_when: str = "", board=None) -> dict:
    """Close an unknown: the finding, proceed / change / stop, the decision settled (or a new one recorded when it was
    already decided), and optionally the next step as a board card. Returns {unknown, decision, task}."""
    conn = mem.db.conn
    u = get(conn, uid)
    if not u:
        raise UnknownError(f"no unknown {uid}")
    if u["status"] == "answered":
        raise UnknownError(f"{uid} is already answered ({u['outcome']})")
    if outcome not in OUTCOMES:
        raise UnknownError(f"outcome is one of {', '.join(OUTCOMES)}")
    if len((finding or "").strip()) < 5:
        raise UnknownError("write what you found (the evidence), not just the outcome")
    decisions = Decisions(mem)
    conclusion = f"{outcome.capitalize()}: {finding.strip()}"
    flips = [revisit_when.strip()] if revisit_when.strip() else []
    d = decisions.get(u["decision_id"]) if u["decision_id"] else None
    if d and d["status"] == "open":
        d = decisions.settle(d["id"], conclusion, evidence_ids=[uid], flips_if=flips)
    else:
        d = decisions.record(d["title"] if d else u["question"][:200], conclusion, question=u["question"],
                             evidence_ids=[uid], flips_if=flips)
    task = None
    if next_step.strip():
        if board is None:
            raise UnknownError("the next step needs the board")
        if not done_when.strip():
            raise UnknownError("a next step needs a done-when you can check")
        task = board.add(next_step.strip(), brief=f"From unknown {uid}: {u['question']}\nFinding: {finding.strip()}",
                         done_when=done_when.strip(), origin=f"unknown:{uid}")
    conn.execute("UPDATE unknowns SET status='answered', finding=?, outcome=?, decision_id=?, next_task_id=?, answered_at=? "
                 "WHERE id=?", (finding.strip()[:2000], outcome, d["id"], task["id"] if task else None, now(), uid))
    return {"unknown": get(conn, uid), "decision": d, "task": task}


def park(conn, uid: str) -> dict:
    """Not worth answering now: out of the open queue, kept for later."""
    u = get(conn, uid)
    if not u:
        raise UnknownError(f"no unknown {uid}")
    conn.execute("UPDATE unknowns SET status='parked' WHERE id=? AND status IN ('open','later')", (uid,))
    return get(conn, uid)


def open_up(conn, uid: str) -> dict:
    """Move a "later" unknown into the open queue (it needs a decision, and room in the queue)."""
    u = get(conn, uid)
    if not u:
        raise UnknownError(f"no unknown {uid}")
    if not u["decision_id"]:
        raise UnknownError("name the decision it affects first (kbos unknown add … --decision)")
    if conn.execute("SELECT COUNT(*) FROM unknowns WHERE status='open'").fetchone()[0] >= MAX_OPEN:
        raise UnknownError(f"{MAX_OPEN} unknowns are already open")
    conn.execute("UPDATE unknowns SET status='open', note='' WHERE id=?", (uid,))
    return get(conn, uid)
