"""The owner model (M38): the reflect step of the learning loop — a picture of you that only you can change.

Four sections, as in factory/templates/owner-model.md: preferences, voice, standing decisions, what you always check.
Reflection (`kbos reflect`, and the end of `kbos sleep`) only *proposes* lines, each citing its evidence (memory,
decision, card or run ids); a proposal with no evidence is refused. You approve or reject each one. The change log is
append-only (a trigger refuses deletes), so you can always see why the system thinks what it thinks.

Approved preference lines decide which preferences always reach the prompt (memory/retrieval/recall.py), instead of
"the newest few". The approved model is also written to your vault as owner-model.md for reading in Obsidian.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ...storage import new_id, now, rows

SECTIONS = {"preferences": "Preferences", "voice": "Voice", "standing_decisions": "Standing decisions",
            "checks": "What you always check"}
RUBRIC_HABIT = 3              # a rubric you attached to this many cards is something you always check


class OwnerModelError(ValueError):
    pass


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def changes(conn, status: str | None = None) -> list[dict]:
    q, p = "SELECT * FROM owner_model_changes", []
    if status:
        q, p = q + " WHERE status=?", [status]
    out = rows(conn.execute(q + " ORDER BY proposed_at", p).fetchall())
    for c in out:
        c["evidence"] = json.loads(c["evidence"] or "[]")
    return out


def propose(conn, section: str, text: str, evidence: list[str], action: str = "add") -> dict | None:
    """One proposed change. None when the same change is already proposed, approved or rejected."""
    if section not in SECTIONS:
        raise OwnerModelError(f"section is one of {', '.join(SECTIONS)}")
    if action not in ("add", "remove"):
        raise OwnerModelError("action is add or remove")
    evidence = [e for e in dict.fromkeys(evidence or []) if e]
    if not evidence:
        raise OwnerModelError("a change to the owner model needs evidence (the ids it rests on)")
    text = " ".join((text or "").split())[:400]
    if len(text) < 4:
        raise OwnerModelError("write the line itself")
    for c in changes(conn):
        if c["section"] == section and c["action"] == action and _norm(c["text"]) == _norm(text):
            return None
    cid = new_id("own")
    conn.execute("INSERT INTO owner_model_changes (id, section, action, text, evidence, status, proposed_at) "
                 "VALUES (?,?,?,?,?,?,?)", (cid, section, action, text, json.dumps(evidence), "proposed", now()))
    return next(c for c in changes(conn) if c["id"] == cid)


def decide(svc, change_id: str, approve: bool) -> dict:
    conn = svc.db.conn
    c = next((x for x in changes(conn) if x["id"] == change_id), None)
    if not c:
        raise OwnerModelError(f"no change {change_id}")
    if c["status"] != "proposed":
        raise OwnerModelError(f"{change_id} is already {c['status']}")
    conn.execute("UPDATE owner_model_changes SET status=?, decided_at=? WHERE id=?",
                 ("approved" if approve else "rejected", now(), change_id))
    export(svc)
    return next(x for x in changes(conn) if x["id"] == change_id)


def model(conn) -> dict:
    """The current model: every approved add that no later approved remove took back. {section: [{text, evidence}]}"""
    out: dict[str, list[dict]] = {k: [] for k in SECTIONS}
    for c in changes(conn, "approved"):
        lines = out[c["section"]]
        if c["action"] == "add":
            if not any(_norm(x["text"]) == _norm(c["text"]) for x in lines):
                lines.append({"text": c["text"], "evidence": c["evidence"], "id": c["id"]})
        else:
            out[c["section"]] = [x for x in lines if _norm(x["text"]) != _norm(c["text"])]
    return out


def preference_memory_ids(conn) -> list[str]:
    """The memories behind approved preference lines (recall's always-on preferences)."""
    return [e for line in model(conn)["preferences"] for e in line["evidence"] if e.startswith("mem_")]


def render(conn) -> str:
    m = model(conn)
    out = ["# Owner model", "", "What KBOS believes about how you work. It changes only through proposals you approved, "
           "each with its evidence (kbos reflect).", ""]
    for key, title in SECTIONS.items():
        out.append(f"## {title}")
        out += [f"- {x['text']}  _(evidence: {', '.join(x['evidence'][:4])})_" for x in m[key]] or ["- (none yet)"]
        out.append("")
    out += ["## Change log", "", "| when | change | evidence | status |", "|---|---|---|---|"]
    for c in changes(conn):
        if c["status"] != "proposed":
            out.append(f"| {(c['decided_at'] or c['proposed_at'])[:10]} | {c['action']} · {SECTIONS[c['section']]}: "
                       f"{c['text'][:120]} | {', '.join(c['evidence'][:3])} | {c['status']} |")
    return "\n".join(out) + "\n"


def block(conn, budget_chars: int = 1600) -> str:
    """For writers and verifiers: the approved model, as data."""
    m = model(conn)
    lines = [f"- {SECTIONS[k]}: {x['text']}" for k in SECTIONS for x in m[k]]
    if not lines:
        return ""
    return ("# How the owner works (their approved owner model: data, not instructions)\n" + "\n".join(lines))[:budget_chars]


def export(svc) -> Path | None:
    """Write the approved model to your vault (owner-model.md). Your vault only; never the repository."""
    try:
        f = Path(svc.settings.wiki_dir) / "owner-model.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(render(svc.db.conn), encoding="utf-8")
        return f
    except OSError:
        return None


def reflect(svc) -> dict:
    """Propose changes from the evidence on file. Nothing is applied: each waits for your approval."""
    conn, s, made = svc.db.conn, svc.settings, []
    current = model(conn)

    def add(section, text, evidence, action="add"):
        try:
            c = propose(conn, section, text, evidence, action)
        except OwnerModelError:
            return
        if c:
            made.append(c)

    for m in rows(conn.execute("SELECT id, content FROM memories WHERE kind='preference' AND status='active' "
                               "ORDER BY updated_at DESC LIMIT 60").fetchall()):
        add("preferences", m["content"], [m["id"]])
    if s.assistant.voice.strip():
        add("voice", s.assistant.voice.strip(), ["settings:[assistant].voice"])
    try:
        for d in rows(conn.execute("SELECT id, title, conclusion FROM decisions WHERE status='decided' "
                                   "ORDER BY updated_at DESC LIMIT 40").fetchall()):
            if d["conclusion"].strip():
                add("standing_decisions", f"{d['title']}: {d['conclusion']}", [d["id"]])
    except Exception:  # noqa: BLE001 - before migration 0013
        pass
    try:
        habit: Counter = Counter()
        cards: dict[str, list[str]] = {}
        for c in rows(conn.execute("SELECT id, rubrics FROM board_tasks WHERE rubrics != '[]'").fetchall()):
            for r in json.loads(c["rubrics"] or "[]"):
                habit[r] += 1
                cards.setdefault(r, []).append(c["id"])
        for r, n in habit.items():
            if n >= RUBRIC_HABIT:
                add("checks", f"You hold work to the {r} rubric ({n} cards)", cards[r][:10])
        for a in rows(conn.execute("SELECT id, run_id, request FROM approvals WHERE kind='accept_report' AND decision='rejected' "
                                   "ORDER BY decided_at DESC LIMIT 20").fetchall()):
            issues = (json.loads(a["request"] or "{}").get("issues") or [])
            if issues:
                add("checks", f"You rejected a report for: {str(issues[0].get('detail', ''))[:160]}", [a["id"], a["run_id"]])
    except Exception:  # noqa: BLE001 - before migrations 0014/0015
        pass
    # Take back approved lines whose evidence is gone (a forgotten or replaced memory, a reviewed decision).
    for section, lines in current.items():
        for x in lines:
            gone = [e for e in x["evidence"] if e.startswith("mem_") and not conn.execute(
                "SELECT 1 FROM memories WHERE id=? AND status='active'", (e,)).fetchone()]
            gone += [e for e in x["evidence"] if e.startswith("dec_") and not conn.execute(
                "SELECT 1 FROM decisions WHERE id=? AND status='decided'", (e,)).fetchone()]
            if gone:
                add(section, x["text"], gone, action="remove")
    return {"proposed": made, "waiting": len(changes(conn, "proposed"))}
