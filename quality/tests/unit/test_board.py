"""The shared board: people, tokens, moves, the agent-ready go signal, the task-definition bounce, idempotent dispatch."""

from __future__ import annotations

import pytest

from kbos.board import AGENT_READY, BoardError, Forbidden, waiting_on

READY = dict(brief="Explain how FTS5 ranks.\n- How does bm25 work in FTS5?\nConstraints:\n- notes only",
             done_when="the bm25 formula is explained with a cited source")


def test_seeded_people_are_you_and_the_agents(services):
    names = {p["name"]: p for p in services.board.people()}
    assert names["you"]["role"] == "owner" and names["you"]["kind"] == "human"
    assert names["researcher"]["kind"] == "agent" and names["claude-code"]["persona"] == ""


def test_a_token_is_shown_once_and_only_its_hash_is_stored(services, monkeypatch):
    b = services.board
    b.add_person("Dev")
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    with pytest.raises(BoardError, match="KBOS_API_TOKEN"):      # no owner token = a teammate would get everything
        b.issue_token("Dev")
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    token = b.issue_token("Dev")
    stored = services.db.conn.execute("SELECT token_hash FROM people WHERE name='Dev'").fetchone()[0]
    assert token not in stored and len(stored) == 64
    assert b.by_token(token)["name"] == "Dev"
    b.revoke("Dev")
    assert b.by_token(token) is None
    with pytest.raises(BoardError):
        b.issue_token("you")


def test_move_and_comment_leave_an_audit_trail(services):
    b = services.board
    c = b.add("Book the venue")
    assert c["status"] == "inbox"
    c = b.move(c["id"], "doing")
    c = b.comment(c["id"], "called them")
    kinds = [x["kind"] for x in c["comments"]]
    assert kinds == ["status", "status", "comment"]
    with pytest.raises(BoardError):
        b.move(c["id"], "someday")


def test_agent_ready_alone_does_nothing_next_is_the_go_signal(services):
    b = services.board
    c = b.add("FTS5 ranking", labels=[AGENT_READY], **READY)
    assert c["run_id"] is None and c["status"] == "inbox"
    c = b.move(c["id"], "next")
    assert c["run_id"].startswith("run_") and c["status"] == "doing"


def test_with_drafting_off_a_vague_card_bounces_back_with_what_is_missing(services):
    services.settings.board.auto_draft = False
    b = services.board
    c = b.add("Improve the landing page", labels=[AGENT_READY], status="next")
    assert c["status"] == "waiting" and c["run_id"] is None
    assert waiting_on("you") in c["labels"]
    assert "Done when" in c["comments"][-1]["body"]


def test_a_title_is_enough_the_missing_parts_are_drafted_and_it_starts(services):
    b = services.board
    c = b.add("What are the plans for the kitchen project", labels=[AGENT_READY], status="next", deliverable="brief")
    assert c["run_id"].startswith("run_") and c["status"] == "doing"
    assert "Constraints:" in c["brief"] and c["done_when"]          # the model gave nothing usable: the defaults
    assert any("I drafted" in x["body"] for x in c["comments"])


def test_drafting_never_overwrites_what_you_wrote(services, monkeypatch):
    b = services.board
    monkeypatch.setattr(type(b), "_ask_draft", lambda self, card: {
        "why": "ignored", "questions": ["Which suppliers are cheapest?"]})
    c = b.add("Kitchen suppliers", brief="We need a shortlist.\n- Who delivers fastest?", done_when="my own test")
    c = b.draft(c["id"])
    assert c["drafted"] == ["the constraints"]
    assert c["brief"].startswith("We need a shortlist.\n- Who delivers fastest?\nConstraints:\n- Start from my notes")
    assert "cheapest" not in c["brief"] and c["done_when"] == "my own test"
    assert b.draft(c["id"])["drafted"] == []                       # nothing left to fill


def test_a_spec_style_brief_gets_sections_added(services, monkeypatch):
    b = services.board
    monkeypatch.setattr(type(b), "_ask_draft", lambda self, card: {"questions": ["Q1?"], "constraints": ["100 words"]})
    c = b.draft(b.add("Spec card", brief="# Spec card\n\n**Objective:** x", deliverable="table")["id"])
    assert "## Research questions\n- Q1?" in c["brief"] and "## Constraints\n- Start from my notes" in c["brief"]
    assert "100 words" not in c["brief"] and c["done_when"].startswith("One table")   # limits and Done when are KBOS's own


def test_a_double_move_starts_one_run(services):
    b = services.board
    c = b.add("FTS5 ranking", labels=[AGENT_READY], status="next", **READY)
    b.move(c["id"], "next")
    b.label(c["id"], add=[AGENT_READY])
    assert services.db.conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1


def test_a_human_assignee_is_never_dispatched(services):
    b = services.board
    b.add_person("Mira")
    c = b.add("Send the outline", assignee="Mira", labels=[AGENT_READY], status="next", **READY)
    assert c["run_id"] is None and c["status"] == "next"


def test_members_change_only_their_cards_and_viewers_nothing(services):
    b = services.board
    b.add_person("Dev")
    b.add_person("Sam", role="viewer")
    mine = b.add("Check captions", by="Dev")
    other = b.add("Owner thing")
    b.move(mine["id"], "doing", by="Dev")
    with pytest.raises(Forbidden):
        b.move(other["id"], "doing", by="Dev")
    with pytest.raises(Forbidden):
        b.comment(other["id"], "hi", by="Sam")


def test_a_member_cannot_start_agents(services):
    b = services.board
    b.add_person("Dev")
    c = b.add("FTS5 ranking", by="Dev", labels=[AGENT_READY], status="next", **READY)
    assert c["run_id"] is None and c["status"] == "waiting"


def test_external_agents_claim_their_cards(services):
    b = services.board
    c = b.add("Refactor the CLI", assignee="claude-code", labels=[AGENT_READY], status="next", **READY)
    assert c["run_id"] is None and c["status"] == "next"
    got = b.claim("claude-code")
    assert got["id"] == c["id"] and got["status"] == "doing"
    assert b.claim("claude-code") is None


def test_a_card_brief_becomes_a_spec(services):
    spec = services.board.spec_for({"title": "T", "brief": READY["brief"], "done_when": READY["done_when"]})
    assert "**Done when:**" in spec and "## Constraints\n- notes only" in spec and "- How does bm25 work in FTS5?" in spec


def test_the_draft_lookup_needs_two_shared_words_and_splits_packed_questions(services):
    from kbos.board import _strs
    b = services.board
    b.add("Review the KBOS council screen")
    b.add("Kitchen suppliers shortlist for KBOS")
    assert b._titles(b.add("Improve KBOS")) == []                       # one shared word pulls in nothing
    assert b._titles(b.add("Council screen fixes")) == ["Card: Review the KBOS council screen"]
    assert _strs(["What changed? Why now?", " "], 4) == ["What changed?", "Why now?"]
