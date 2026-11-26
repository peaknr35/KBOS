"""Decision records: evidence → assumptions → conclusion → what would change it → outcome.

A `decision` memory only says *that* something was decided. A record keeps *why*, so it can be revisited: sleep raises an
insight when `review_on` arrives, and the outcome you record becomes a memory (trust high: your words) that links back
here, so recall can surface "last time you assumed X" on the next similar decision. Records never edit memories."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta

from ...storage import activity, new_id, now, row, rows

LIST_FIELDS = ("options", "assumptions", "flips_if", "evidence_ids")
REVIEW = re.compile(r"^(\d+)\s*([dwm])$")


def review_date(value: str | None, today: date | None = None) -> str | None:
    """'30d' / '2w' / '3m' / 'YYYY-MM-DD' → YYYY-MM-DD (None stays None)."""
    if not value:
        return None
    m = REVIEW.match(str(value).strip().lower())
    if not m:
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except ValueError:
            raise ValueError(f"review is 30d / 2w / 3m or YYYY-MM-DD, not {str(value).strip()[:40]!r}") from None
    n, unit = int(m[1]), m[2]
    return ((today or date.today()) + timedelta(days=n * {"d": 1, "w": 7, "m": 30}[unit])).isoformat()


def _out(r: dict | None) -> dict | None:
    if r is None:
        return None
    for f in LIST_FIELDS:
        r[f] = json.loads(r[f] or "[]")
    return r


class Decisions:
    def __init__(self, memory):
        self.memory, self.conn = memory, memory.db.conn

    def record(self, title: str, conclusion: str = "", *, question: str = "", options=(), assumptions=(), flips_if=(),
               evidence_ids=(), decided_by: str = "user", review: str | None = None, run_id: str | None = None) -> dict:
        did = new_id("dec")
        review_on = review_date(review)          # a bad review date fails before anything is written
        status = "open" if decided_by == "kbos" else "decided"      # KBOS drafts; you (or your AI tool, named) decide
        self.conn.execute(
            "INSERT INTO decisions (id, title, question, options, conclusion, assumptions, flips_if, evidence_ids, decided_by, "
            "status, review_on, run_id, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (did, title.strip()[:200], question, json.dumps(list(options)), conclusion, json.dumps(list(assumptions)),
             json.dumps(list(flips_if)[:5]), json.dumps(list(evidence_ids)), decided_by, status, review_on,
             run_id, now(), now()))
        activity(self.conn, "decision", f"decision · {title[:100]}", {"id": did, "status": status, "decided_by": decided_by})
        return self.get(did)

    def get(self, did: str) -> dict | None:
        return _out(row(self.conn.execute("SELECT * FROM decisions WHERE id=?", (did,)).fetchone()))

    def list(self, status: str | None = None, limit: int = 50) -> list[dict]:
        q, p = "SELECT * FROM decisions", []
        if status:
            q, p = q + " WHERE status=?", [status]
        return [_out(r) for r in rows(self.conn.execute(q + " ORDER BY created_at DESC LIMIT ?", p + [limit]).fetchall())]

    def due(self, today: str | None = None) -> list[dict]:
        """Decided (or drafted) records whose review date has come and that have no outcome yet."""
        return [_out(r) for r in rows(self.conn.execute(
            "SELECT * FROM decisions WHERE status IN ('open','decided') AND review_on IS NOT NULL AND review_on <= ? "
            "ORDER BY review_on", (today or date.today().isoformat(),)).fetchall())]

    def settle(self, did: str, conclusion: str, *, evidence_ids=(), flips_if=(), review: str | None = None) -> dict:
        """An open draft becomes your decision with this conclusion (M35: an answered unknown). Evidence and what would
        change it are added to what's there; a decided record is never rewritten (record a new one instead)."""
        d = self.get(did)
        if d is None:
            raise KeyError(did)
        if d["status"] != "open":
            raise ValueError(f"{did} is already {d['status']}: record a new decision instead of rewriting it")
        ev = list(dict.fromkeys([*d["evidence_ids"], *evidence_ids]))
        fl = list(dict.fromkeys([*d["flips_if"], *flips_if]))[:5]
        self.conn.execute("UPDATE decisions SET conclusion=?, evidence_ids=?, flips_if=?, status='decided', decided_by='user', "
                          "review_on=COALESCE(?, review_on), updated_at=? WHERE id=?",
                          (conclusion, json.dumps(ev), json.dumps(fl), review_date(review), now(), did))
        activity(self.conn, "decision", f"decision settled · {d['title'][:100]}", {"id": did})
        return self.get(did)

    def confirm(self, did: str) -> dict:
        """You accept a run's draft as your decision."""
        self.conn.execute("UPDATE decisions SET status='decided', decided_by='user', updated_at=? WHERE id=? AND status='open'",
                          (now(), did))
        return self.get(did)

    def outcome(self, did: str, text: str, source: tuple[str, str] | None = None) -> dict:
        """How it turned out → a memory that names what was assumed, so the next decision can learn from it."""
        d = self.get(did)
        if d is None:
            raise KeyError(did)
        lesson = f"Decision “{d['title']}”: concluded {d['conclusion'] or '(no conclusion recorded)'}"
        if d["assumptions"]:
            lesson += f", assuming {'; '.join(d['assumptions'])}"
        lesson += f". Outcome: {text.strip()}"
        mem = self.memory.remember(lesson[:1500], kind="note", source=source or ("user", f"decision:{did}"))
        self.conn.execute("UPDATE decisions SET outcome=?, status='reviewed', lesson_memory_id=?, updated_at=? WHERE id=?",
                          (text.strip(), getattr(mem, "memory_id", None), now(), did))
        activity(self.conn, "decision", f"decision reviewed · {d['title'][:100]}", {"id": did, "status": "reviewed"})
        return self.get(did)


def render(d: dict) -> str:
    by = {"kbos": " · by KBOS", "user": ""}.get(d["decided_by"], f" · via {d['decided_by']}")   # mcp:<tool>: the AI tool
    lines = [f"{d['id']}  [{d['status']}{by}]  {d['title']}"]
    if d["question"]:
        lines.append(f"  question:   {d['question']}")
    if d["conclusion"]:
        lines.append(f"  conclusion: {d['conclusion']}")
    lines += [f"  assumes:    {a}" for a in d["assumptions"]] + [f"  flips if:   {f}" for f in d["flips_if"]]
    if d["review_on"]:
        lines.append(f"  review on:  {d['review_on']}")
    if d["outcome"]:
        lines.append(f"  outcome:    {d['outcome']}")
    return "\n".join(lines)
