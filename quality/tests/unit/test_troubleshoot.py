"""Guided troubleshooting (M58): checks rule causes in and out, the cheapest useful check comes next, a cause is
named only when it's the only one left and confirmed, contradictions stop, and no fix is called proven."""

import pytest

from kbos import troubleshoot as T
from kbos.paths import TROUBLESHOOT_TEMPLATES

DEMO = TROUBLESHOOT_TEMPLATES / "no-hot-water.yaml"


@pytest.fixture
def pb():
    return T.load(DEMO)


def test_shipped_playbooks_are_valid():
    assert T.load(DEMO).problems == []
    assert T.load(TROUBLESHOOT_TEMPLATES / "_template.yaml").problems == []


def test_yes_and_no_answers_stay_words_and_a_cut_text_is_caught(tmp_path):
    t = T.load(TROUBLESHOOT_TEMPLATES / "_template.yaml")
    assert set(t.questions["first_check"]["answers"]) == {"yes", "no"}            # not True / False
    assert T.verdict(t, {"first_check": "yes"})["status"] == "cause"
    cut = tmp_path / "cut.yaml"
    cut.write_text(DEMO.read_text(encoding="utf-8").replace(
        '"If it goes out again, replace the thermocouple"', "If it goes out again, replace the thermocouple"), encoding="utf-8")
    assert any("unexpected field" in p for p in T.load(cut).problems)


def test_validation_catches_broken_references(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("id: bad\ntitle: Bad\nchecks:\n  - {id: q1, text: 'Q?', cost: 1, answers: {a: {supports: [ghost]}, b: {}}}\n"
                   "causes:\n  - {id: real, label: Real, confirm: {question: q9, answer: a}, fixes: []}\n", encoding="utf-8")
    problems = T.load(bad).problems
    assert any("unknown cause 'ghost'" in p for p in problems)
    assert any("confirming check 'q9'" in p for p in problems) and any("no fixes" in p for p in problems)


def test_cheapest_useful_check_first_and_no_cause_until_one_is_left(pb):
    v = T.verdict(pb, {})
    assert v["status"] == "need_check" and pb.questions[v["next"]]["cost"] == 1 and v["cause"] is None
    v = T.verdict(pb, {"heater_type": "gas", "which_taps": "all"})
    assert v["status"] == "need_check" and set(v["left"]) == {"pilot_out", "thermostat_low"}
    assert "tripped_breaker" in v["ruled_out"] and "gas" in v["ruled_out"]["tripped_breaker"][0]   # says which reading


def test_a_cause_is_named_only_when_it_is_the_one_left_and_confirmed(pb):
    v = T.verdict(pb, {"heater_type": "gas", "which_taps": "all", "thermostat": "normal"})
    assert v["status"] == "need_check" and v["next"] == "pilot"            # one left, but not confirmed yet
    v = T.verdict(pb, {"heater_type": "gas", "which_taps": "all", "thermostat": "normal", "pilot": "out"})
    assert v["status"] == "cause" and v["cause"] == "pilot_out" and v["fixes"]
    text = T.render(pb, v)
    assert "fix to try" in text and "Not proven" in text and "proven" not in text.replace("Not proven", "")


def test_contradicting_readings_stop(pb):
    v = T.verdict(pb, {"heater_type": "electric", "pilot": "out"})
    assert v["status"] == "contradiction" and v["cause"] is None


def test_every_cause_ruled_out_goes_to_a_person(pb):
    v = T.verdict(pb, {"heater_type": "gas", "which_taps": "all", "thermostat": "normal", "pilot": "lit"})
    assert v["status"] == "no_cause" and "person" in v["why"]


def test_yours_win_and_chat_finds_the_playbook(services, tmp_path):
    services.settings.playbooks_dir.mkdir(parents=True, exist_ok=True)
    mine = DEMO.read_text(encoding="utf-8").replace("title: No hot water", "title: No hot water (our version)")
    (services.settings.playbooks_dir / "no-hot-water.yaml").write_text(mine, encoding="utf-8")
    assert T.available(services.settings)["no-hot-water"].title == "No hot water (our version)"
    assert T.match(services.settings, "the water heater is not working").id == "no-hot-water"
    assert T.match(services.settings, "what is the weekend callout fee") is None


async def test_ai_tools_walk_it_read_only(services):
    from mcp import Client

    from kbos.mcp import build_server
    async with Client(build_server(services)) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
        got = "\n".join(x.text for x in (await c.call_tool("troubleshoot", {"playbook": "no-hot-water",
                                                                         "readings": {"heater_type": "gas"}})).content)
    assert tools["troubleshoot"].annotations.read_only_hint is True
    assert "next check" in got and "ruled out: tripped breaker" in got
