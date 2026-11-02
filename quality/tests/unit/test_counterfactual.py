"""M67 counterfactual memories: council options that lost become labelled notes, never facts. They are recalled with
their label, never rival or echo what you said, never feed claims, and stay out of the session brief."""

from __future__ import annotations

from kbos import session_brief
from kbos.memory.semantic import counterfactual
from kbos.runtime import council
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

OPTS = ["Raise for new clients", "Raise for everyone", council.DONT]


def _card(scores, why="Existing clients churn at 2% a month"):
    return {"option_scores": dict(zip(OPTS, scores, strict=True)), "why": [why], "change_mind": "churn above 5%",
            "risk": "r", "call": "c"}


def _verdict():
    cards = {"offer": _card([8, 7, 2]), "money": _card([7, 4, 3])}
    v = council.score(cards, {"offer": 2, "money": 1}, OPTS)
    return {**v, "options": OPTS, "cruxes": []}, cards


def test_each_losing_option_gets_six_sections_and_the_banner_first(services):
    v, cards = _verdict()
    ids = counterfactual.distil(services, "Should I raise coaching prices?", v, cards, "art_council1")
    assert len(ids) == 1                                   # the winner and "Don't do it" are skipped
    m = services.db.conn.execute("SELECT kind, subject, content, trust FROM memories WHERE id=?", (ids[0],)).fetchone()
    assert (m["kind"], m["subject"]) == ("note", "counterfactual") and m["trust"] == "low"
    text = m["content"]
    assert text.splitlines()[0] == counterfactual.BANNER and "Option: Raise for everyone" in text
    heads = ["## What surprised", "## Technique emerged", "## Transfers to", "## Kill verdict", "## Build shape",
             "## Open questions"]
    assert [text.index(h) for h in heads] == sorted(text.index(h) for h in heads)
    assert "Never built" in text and "churn above 5%" in text and "Existing clients churn" in text
    src = services.db.conn.execute("SELECT source_type, source_id FROM memory_sources WHERE memory_id=?", (ids[0],)).fetchone()
    assert tuple(src) == ("run", "art_council1")
    assert counterfactual.distil(services, "Should I raise coaching prices?", v, cards, "art_council1") == []   # no repeats


def test_recall_shows_the_label_and_the_banner(services):
    v, cards = _verdict()
    counterfactual.distil(services, "Should I raise coaching prices for everyone?", v, cards, "art_c")
    text = services.memory.recall("raise coaching prices for everyone").text
    assert "[note, COUNTERFACTUAL]" in text and counterfactual.BANNER in text


def test_it_never_rivals_or_absorbs_what_you_say_and_stays_out_of_claims(services):
    v, cards = _verdict()
    counterfactual.distil(services, "Should I raise coaching prices?", v, cards, "art_c")
    d = services.memory.remember("Option: Raise for everyone", kind="note")
    assert d.action == "accept"                            # yours, not folded into the counterfactual as an echo
    services.memory.build_claims(publish=False)
    rows = services.db.conn.execute("SELECT source_ids FROM claims").fetchall()
    cf = services.db.conn.execute("SELECT id FROM memories WHERE subject='counterfactual'").fetchone()[0]
    assert not any(cf in (r[0] or "") for r in rows)


def test_the_session_brief_leaves_counterfactuals_out(services, tmp_path, monkeypatch):
    v, cards = _verdict()
    counterfactual.distil(services, "Should I raise coaching prices?", v, cards, "art_c", scope="project:Harbor")
    services.memory.remember("The Harbor demo runs on Friday", kind="fact", scope="project:Harbor")
    monkeypatch.setattr(session_brief, "project_scope", lambda conn, cwd: "project:Harbor")
    brief = session_brief.build(services.db.conn, tmp_path)
    assert "Harbor demo" in brief and "COUNTERFACTUAL" not in brief and "never shipped" not in brief


async def test_a_council_run_writes_counterfactuals_from_its_saved_artifact(tmp_path):
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Pricing notes", "# Pricing\n\nWe charge $2,000 a month for coaching; 15 clients.")
    run = council.create_council(svc, "Should I raise coaching prices to $3,500 for new clients?", quick=True,
                                 seats=["offer", "money", "customer", "people"])
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    art = svc.artifacts.latest(run["id"], "council")
    v = svc.artifacts.read_json(art["id"])["verdict"]
    losers = [o for o in v["options"] if o != v["recommended"] and not o.lower().startswith("don't")]
    got = svc.db.conn.execute("SELECT s.source_id FROM memories m JOIN memory_sources s ON s.memory_id=m.id "
                              "WHERE m.subject='counterfactual'").fetchall()
    assert len(got) == len(losers) and all(r[0] == art["id"] for r in got)
