"""Research that ends in a decision (M35): an unknown with no decision waits under "later", the open queue is capped,
answering one settles the decision with the finding as evidence and can add the next step to the board, and an
overdue one shows on Today."""

from __future__ import annotations

import pytest

from kbos.memory.semantic import unknowns as U
from kbos.memory.semantic.decisions import Decisions


def test_no_decision_means_later(services):
    u = U.add(services.memory, "Is SQLite fast enough for 1M passages?")
    assert u["status"] == "later" and "no decision" in u["note"]
    with pytest.raises(U.UnknownError, match="decision"):
        U.open_up(services.db.conn, u["id"])


def test_a_decision_in_words_opens_a_draft(services):
    u = U.add(services.memory, "Do imports need a background worker?", decision="Sync vs queued imports",
              test="import 10 varied URLs and time them", due="3d")
    assert u["status"] == "open" and u["decision_id"].startswith("dec_") and u["due_on"]
    d = Decisions(services.memory).get(u["decision_id"])
    assert d["status"] == "open" and d["question"] == "Do imports need a background worker?"


def test_the_open_queue_is_capped(services):
    for i in range(U.MAX_OPEN):
        assert U.add(services.memory, f"Question number {i}?", decision=f"Decision {i}")["status"] == "open"
    extra = U.add(services.memory, "One question too many?", decision="Decision X")
    assert extra["status"] == "later" and "already open" in extra["note"]


def test_answering_settles_the_decision_and_adds_the_next_step(services):
    u = U.add(services.memory, "Do imports need a background worker?", decision="Sync vs queued imports")
    r = U.answer(services.memory, u["id"], "9 of 10 imports took under 2 s; one took 14 s.", "proceed",
                 revisit_when="imports regularly take over 5 s", next_step="Keep imports synchronous",
                 done_when="an import over 5 s is logged as slow", board=services.board)
    assert r["unknown"]["status"] == "answered" and r["unknown"]["outcome"] == "proceed"
    d = r["decision"]
    assert d["id"] == u["decision_id"] and d["status"] == "decided" and d["conclusion"].startswith("Proceed:")
    assert u["id"] in d["evidence_ids"] and "imports regularly take over 5 s" in d["flips_if"]
    assert r["task"]["title"] == "Keep imports synchronous" and r["unknown"]["next_task_id"] == r["task"]["id"]
    with pytest.raises(U.UnknownError, match="already answered"):
        U.answer(services.memory, u["id"], "again and again", "stop")


def test_answering_needs_a_finding_and_a_checkable_next_step(services):
    u = U.add(services.memory, "Will customers pay for the audit?", decision="Price the audit", category="product")
    with pytest.raises(U.UnknownError, match="what you found"):
        U.answer(services.memory, u["id"], "", "proceed")
    with pytest.raises(U.UnknownError, match="done-when"):
        U.answer(services.memory, u["id"], "Two of five said yes at $500.", "change", next_step="Offer a pilot",
                 board=services.board)


def test_a_decided_record_is_never_rewritten(services):
    dec = Decisions(services.memory).record("Use SQLite", "Yes: one file, no server.")
    u = U.add(services.memory, "Is SQLite still enough at 2M passages?", decision=dec["id"])
    r = U.answer(services.memory, u["id"], "Search stays under 300 ms on an SSD.", "proceed")
    assert r["decision"]["id"] != dec["id"]                                   # a new record
    assert Decisions(services.memory).get(dec["id"])["conclusion"] == "Yes: one file, no server."


def test_overdue_unknowns_show_on_today(services):
    u = U.add(services.memory, "Which OCR handles receipts?", decision="Pick an OCR", due="2020-01-01")
    today = services.memory.today()
    assert [x["id"] for x in today["unknowns_overdue"]] == [u["id"]] and today["unknowns_open"] == 1
