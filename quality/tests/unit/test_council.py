"""M25: the council (seats argue, the Chair scores): pure scoring, card checks, quotes, the durable meeting, lenses."""

from __future__ import annotations

from kbos.runtime import council, scheduler
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

OPTS = ["Raise for new clients", "Raise for everyone", council.DONT]


def card(scores, ruin="none", door="two-way", conf=4, pillar=7, **kw):
    return {"stance": "Yes", "option_scores": dict(zip(OPTS, scores, strict=True)), "pillar_score": pillar, "confidence": conf,
            "ruin_risk": ruin, "door": door, "call": "c", "why": [], "risk": "r", "change_mind": "m", "this_week": "t",
            "question": "q", **kw}


def test_score_bands_math_spread_confidence():
    cards = {"offer": card([8, 6, 3]), "money": card([6, 4, 5], conf=3), "customer": card([8, 7, 2])}
    w = {"offer": 3, "money": 2, "customer": 1}
    v = council.score(cards, w, OPTS)
    assert v["recommended"] == OPTS[0] and v["score"] == round((3 * 8 + 2 * 6 + 1 * 8) / 6, 1) == 7.3
    assert v["label"] == "GO WITH CONDITIONS" and v["spread"] == 2.0
    assert v["math"][OPTS[0]] == "(3x8 + 2x6 + 1x8) / 6 = 7.3"
    assert v["confidence"] == round((4 + 3 + 4) / 3 * 2)
    high = council.score({"a": card([9, 1, 1]), "b": card([8, 1, 1])}, {"a": 3, "b": 1}, OPTS)
    assert high["label"] == "GO"


def test_ruin_cap_one_way_cap_and_dont_on_top():
    w = {"a": 3, "b": 1, "c": 1}
    ruin = council.score({"a": card([9, 2, 1]), "b": card([9, 2, 1], ruin="likely"), "c": card([9, 2, 1])}, w, OPTS)
    assert ruin["label"] == "RESHAPE" and ruin["ruin"] == ["b"] and "Ruin cap" in ruin["overrides"][0]
    door = council.score({"a": card([9, 2, 1], door="one-way"), "b": card([9, 2, 1], door="one-way"),
                          "c": card([4, 2, 1], door="one-way")}, {"a": 3, "b": 3, "c": 1}, OPTS)
    assert door["score"] >= 7.5 and door["label"] == "GO WITH CONDITIONS" and door["spread"] == 5.0
    dont = council.score({"a": card([3, 2, 8]), "b": card([4, 2, 7])}, {"a": 3, "b": 1}, OPTS)
    assert dont["recommended"] == council.DONT and dont["label"] == "DON'T DO IT"
    weak = council.score({"a": card([7, 2, 1], pillar=3), "b": card([7, 2, 1])}, {"a": 3, "b": 1}, OPTS)
    assert weak["weak_pillars"] == ["a"]


def test_unanimity_and_code_cruxes():
    same = {"a": card([8, 3, 2]), "b": card([8.5, 3, 2]), "c": card([8, 4, 2])}
    assert council.unanimous(same, OPTS)
    assert not council.unanimous({"a": card([8, 3, 2]), "b": card([3, 8, 2])}, OPTS)
    cr = council._code_cruxes(same, OPTS, True)
    assert any("Unanimous" in c["crux"] for c in cr)


def test_card_validation_and_quote_check():
    good, why = council.validate_card({**card([7, 5, 2]), "option_scores": {"A": 7, "B": 5, "C": 2}, "door": "ONE-WAY"}, OPTS)
    assert good and good["option_scores"][OPTS[0]] == 7.0 and good["door"] == "one-way"   # letters accepted, case fixed
    bad, why = council.validate_card({"stance": "Yes"}, OPTS)
    assert bad is None and "missing" in why
    c = {"why": [{"point": "p", "quote": "Price is what you pay", "source": "Q1"},
                 {"point": "p2", "quote": "a line nobody wrote", "source": "Q1"}]}
    assert council.verify_quotes(c, {"Q1": "He said: “Price is what you pay; value is what you get.”"}) == 1
    assert "quote" in c["why"][0] and "quote" not in c["why"][1] and "removed" in c["why"][1]["note"]


def _svc(tmp_path):
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Pricing notes", "# Pricing\n\nWe charge $2,000 a month for coaching; 15 clients; close rate 50%.")
    return svc


async def test_quick_council_runs_end_to_end_and_records_a_decision(tmp_path):
    svc = _svc(tmp_path)
    run = council.create_council(svc, "Should I raise coaching prices to $3,500 for new clients?", quick=True,
                                 seats=["offer", "money", "customer", "people"])
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    d = scheduler.run_detail(svc, run["id"])
    assert d["status"] == "done", [(t["role"], t["error"]) for t in d["tasks"]]
    md = d["report"]["markdown"]
    assert md.startswith("# Council verdict:") and "## Option scores (weighted)" in md and "Money and risk" in md
    art = svc.artifacts.latest(run["id"], "council")
    v = svc.artifacts.read_json(art["id"])["verdict"]
    assert v["board"] == ["offer", "money", "customer", "people"] and v["options"][-1] == council.DONT
    assert v["decision_id"] and svc.decisions.get(v["decision_id"])["flips_if"]
    assert v["last_round"] == 2                           # quick + converged + no ruin: round 3 skipped


async def test_ask_mode_waits_for_the_owner_then_seats_who_they_name(tmp_path):
    svc = _svc(tmp_path)
    council.save_roster(svc.settings, board="ask")
    run = council.create_council(svc, "Should I hire a second coach?", quick=True)
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    assert scheduler.get_run(svc, run["id"])["status"] == "awaiting_input"
    scheduler.answer_task(svc, run["id"], "seats: people, money, operations\n\nWe have $40k in the bank.")
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    v = svc.artifacts.read_json(svc.artifacts.latest(run["id"], "council")["id"])["verdict"]
    assert v["board"] == ["people", "money", "operations"] and "$40k in the bank" in v["brief"]


def test_roster_lens_and_guard(tmp_path):
    s = make_settings(tmp_path)
    seats = council.load_seats(s)
    assert {"strategy", "money", "devils-advocate"} <= set(seats) and seats["money"].get("guard")
    lens = council.add_lens(s, "Morgan Example", "Money and behaviour", "Will this still feel right in a bad year?",
                            collection="reference")
    assert council.load_seats(s)[lens["key"]]["kind"] == "lens"
    board = council._recommend(council.load_seats(s), ["strategy", "offer"], False, s)
    assert "money" in board and "devils-advocate" in board   # downside guard + dissent always seated on a full council
    council.save_roster(s, board="auto", default=["offer", "money"])
    assert council.roster(s) == {"board": "auto", "default": ["offer", "money"]}
    council.remove_lens(s, lens["key"])
    assert lens["key"] not in council.load_seats(s)
