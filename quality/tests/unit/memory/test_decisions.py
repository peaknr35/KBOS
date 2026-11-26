"""memory/decisions.py: decision records are kept with their reasoning, sleep asks how they turned out on the review date,
the outcome becomes a linked memory, and a 'decision' run leaves a draft for you to confirm."""

from __future__ import annotations

from datetime import date

from kbos.memory.reports.briefing import build_briefing, render_briefing
from kbos.memory.semantic.decisions import review_date
from kbos.memory.loop.consolidate import consolidate
from kbos.runtime import scheduler


def test_review_dates():
    d = date(2026, 10, 27)
    assert review_date("30d", d) == "2026-11-26" and review_date("2w", d) == "2026-11-10"
    assert review_date("2027-01-05") == "2027-01-05" and review_date(None) is None


def test_record_and_outcome_becomes_a_linked_memory(services):
    dec = services.decisions
    d = dec.record("Launch the product in November", "Launch now", assumptions=["costs stay flat"],
                   flips_if=["runway drops below 3 months"], review="0d")
    assert d["status"] == "decided" and d["assumptions"] == ["costs stay flat"] and dec.due()[0]["id"] == d["id"]

    done = dec.outcome(d["id"], "costs doubled in month two; should have waited")
    assert done["status"] == "reviewed" and done["lesson_memory_id"] and not dec.due()
    mem = services.db.conn.execute("SELECT content FROM memories WHERE id=?", (done["lesson_memory_id"],)).fetchone()[0]
    assert "assuming costs stay flat" in mem and "costs doubled" in mem
    src = services.db.conn.execute("SELECT source_type, source_id FROM memory_sources WHERE memory_id=?",
                                   (done["lesson_memory_id"],)).fetchone()
    assert tuple(src) == ("user", f"decision:{d['id']}")


async def test_sleep_and_briefing_surface_due_decisions_once(services):
    d = services.decisions.record("Switch hosting to Cloud Run", "Switch", review="0d")
    await consolidate(services, use_llm=False)
    await consolidate(services, use_llm=False)
    due = services.db.conn.execute("SELECT title, body FROM insights WHERE kind='decision'").fetchall()
    assert len(due) == 1 and "Cloud Run" in due[0][0] and d["id"] in due[0][1]   # once per week, not every sleep
    b = build_briefing(services.memory)
    assert b["decisions_due"][0]["id"] == d["id"] and "decision(s) due for review" in render_briefing(b)


def test_a_decision_run_leaves_a_draft_to_confirm(services):
    run = scheduler.create_run(services, "Pick a database", spec="# Pick a database\n\n**Objective:** SQLite or Postgres?\n\n"
                               "**Deliverable:** decision\n\n## Research questions\n- q", approved=True)
    verification = {"passed": True, "conclusion": "Stay on SQLite", "flips_if": ["more than one writer machine"],
                    "issues": [{"type": "assumption", "detail": "one machine writes"}]}
    scheduler._draft_decision(services, scheduler.get_run(services, run["id"]), verification)
    d = services.decisions.list()[0]
    assert (d["decided_by"], d["status"], d["conclusion"], d["run_id"]) == ("kbos", "open", "Stay on SQLite", run["id"])
    assert d["assumptions"] == ["one machine writes"]
    assert services.decisions.confirm(d["id"])["status"] == "decided"


def test_an_ordinary_report_run_leaves_no_draft(services):
    run = scheduler.create_run(services, "x", spec="# x\n\n## Research questions\n- q", approved=True)
    scheduler._draft_decision(services, scheduler.get_run(services, run["id"]), {"passed": True, "issues": []})
    assert services.decisions.list() == []


def test_daily_loop_ticks_itself_from_what_really_happened(services):
    from kbos.memory.reports.briefing import daily_loop
    before = {x["key"]: x["done"] for x in daily_loop(services.db.conn, 0)}
    assert before == {"ask": False, "rate": False, "teach": False, "decide": False, "clear": True, "handoff": False}
    services.memory.remember("Prefer concise reports", kind="preference")
    services.memory.remember("Next: wire the export button", kind="handoff")
    after = {x["key"]: x["done"] for x in daily_loop(services.db.conn, 2)}
    assert after["teach"] and after["handoff"] and not after["clear"]
    text = render_briefing(build_briefing(services.memory))
    assert "Today's loop" in text and "[x] Write tonight's handoff" in text


def test_teach_counts_only_what_you_wrote(services):
    from kbos.memory.reports.briefing import daily_loop
    services.memory.remember("Board card done: export", kind="note", source=("kbos", "board:card_x"))
    assert not {x["key"]: x["done"] for x in daily_loop(services.db.conn, 0)}["teach"]


def test_synapse_weights_stay_numbers(services):
    import struct

    import numpy as np

    from kbos.memory.loop.consolidate import link, repair_weights
    conn = services.db.conn
    a = services.memory.remember("Alpha fact about the ledger", kind="fact").memory_id
    b = services.memory.remember("Beta fact about the export", kind="fact").memory_id
    c = services.memory.remember("Gamma fact about the backups", kind="fact").memory_id
    link(conn, a, b, np.float32(0.83), "semantic 0.83")                # a numpy float from the vectors' cosine
    x, y = sorted((a, c))                                               # a weight already saved as raw bytes by the old code
    conn.execute("INSERT INTO associations (a, b, weight, reason, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                 (x, y, struct.pack("<f", 0.9), "semantic 0.90", "2026-10-30", "2026-10-30"))
    assert repair_weights(conn) == 1
    types = {r[0] for r in conn.execute("SELECT typeof(weight) FROM associations")}
    assert types == {"real"}
    link(conn, a, c, 0.5, "again")                                      # strengthening a repaired link still works
