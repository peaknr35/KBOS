"""Memory round 2 (M56): two clocks (true when / known when), dates read from the sentence, plans that aren't facts,
facts told out of order, the append-only history (`why`), the capture switch, and non-English text without a model.
Ideas after Graphiti (two time axes, out-of-order rule, dedupe rules) and Mem0 (history with an actor)."""

from datetime import date

from kbos.memory.metamemory import admission as policy
from kbos.services import Services
from tests.conftest import make_settings


def _age(svc, mid, created, **cols):
    sets = ", ".join(f"{k}=?" for k in ("created_at", *cols))
    svc.db.conn.execute(f"UPDATE memories SET {sets} WHERE id=?", (created, *cols.values(), mid))


def test_since_dates_are_read_against_the_day_said_and_never_guessed():
    today = date(2026, 11, 1)
    assert policy.since_date("I've lived in Madrid since March.", today) == "2026-03-01"
    assert policy.since_date("since December", today) == "2025-12-01"          # the latest December not in the future
    assert policy.since_date("from May 2025", today) == "2025-05-01"
    assert policy.since_date("since last month", today) == "2026-10-01"
    assert policy.since_date("since 2026-02-14", today) == "2026-02-14"
    assert policy.since_date("I'll send it by Friday", today) is None          # a deadline is not a start


def test_two_clocks_true_then_versus_known_then(services):
    lisbon = services.memory.remember("I live in Lisbon").memory_id
    _age(services, lisbon, "2026-01-05T09:00:00+00:00")
    madrid = services.memory.remember("I have lived in Madrid since 2026-03-01")
    assert madrid.action == "accept"
    old = services.memory.get(lisbon)
    assert old["valid_until"] == "2026-03-01" and old["expired_at"]             # stopped being true in March, learned now
    true_april = services.memory.recall("where do I live", as_of="2026-04-01")
    known_april = services.memory.recall("where do I live", as_of="2026-04-01", as_known=True)
    assert true_april.ids == [madrid.memory_id]
    assert known_april.ids == [lisbon] and "known on 2026-04-01" in known_april.text   # in April KBOS still believed Lisbon


def test_a_plan_is_not_a_current_fact(services):
    services.memory.observe("I live in Lisbon.")
    d = services.memory.observe("I will move to Berlin next month.")
    assert all(x.kind != "fact" for x in d)
    p = services.memory.recall("where do I live")
    assert "Lisbon" in p.text and "DISPUTED" not in p.text


def test_a_fact_told_late_but_true_earlier_becomes_history(services):
    madrid = services.memory.remember("I have lived in Madrid since 2026-06-01").memory_id
    lisbon = services.memory.remember("I have lived in Lisbon since 2024-01-01")
    assert lisbon.action == "accept" and "kept as history" in lisbon.reason
    m = services.memory.get(lisbon.memory_id)
    assert m["status"] == "superseded" and m["superseded_by"] == madrid and m["valid_until"] == "2026-06-01"
    assert services.memory.get(madrid)["status"] == "active"
    assert "Madrid" in services.memory.recall("where do I live").text
    assert services.memory.recall("where do I live", as_of="2025-01-01").ids == [lisbon.memory_id]


def test_different_numbers_are_different_facts(services):
    services.memory.observe("My goal is to read 20 books this year.")
    d = services.memory.observe("My goal is to read 30 books this year.")[0]
    assert d.action == "accept"


def test_why_tells_the_whole_story_and_purge_leaves_none(services):
    lisbon = services.memory.observe("I live in Lisbon.")[0].memory_id
    berlin = services.memory.remember("I live in Berlin", source=("board", "card_1")).memory_id   # an agent: a conflict
    services.memory.resolve_conflict(berlin, lisbon)
    w = services.memory.why(lisbon)
    assert [e["event"] for e in w["events"]][:2] == ["add", "conflict"]          # added, then contradicted by Berlin
    assert any(e["event"] == "supersede" and e["related_id"] == berlin for e in w["events"])
    assert any(e["event"] == "resolve" and e["actor"] == "user" for e in w["events"])
    assert w["replaced_by"]["id"] == berlin
    services.memory.forget(berlin, purge=True)
    left = services.db.conn.execute("SELECT COUNT(*) FROM memory_events WHERE memory_id=? OR related_id=?", (berlin, berlin)).fetchone()[0]
    assert left == 0


def test_approval_and_trust_are_recorded_with_who(services):
    d = services.memory.observe("My boss said I love spreadsheets.")[0]
    services.memory.approve(d.memory_id)
    services.memory.set_trust(d.memory_id, "high")
    events = [(e["event"], e["actor"]) for e in services.memory.why(d.memory_id)["events"]]
    assert events == [("propose", "message"), ("approve", "user"), ("trust", "user")]


def test_capture_switch_pauses_chat_but_not_remember(tmp_path):
    svc = Services(make_settings(tmp_path, memory={"observe": False}), db_path=tmp_path / "kbos.sqlite")
    assert svc.memory.observe("I live in Lisbon.") == []
    assert svc.memory.remember("I live in Lisbon").action == "accept"


def test_non_english_without_a_model_waits_instead_of_vanishing(services):
    services.memory.llm = None                     # no model to read it (a model's "keep / skip" is used when there is one)
    d = services.memory.observe("Prefiero los correos cortos y directos.")
    assert len(d) == 1 and d[0].action == "propose" and "not English" in d[0].reason
    assert services.memory.get(d[0].memory_id)["content"] == "Prefiero los correos cortos y directos."   # your words, as said
