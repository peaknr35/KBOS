"""M68: the portability harness grades what each arm hands over, with a fake model (the real run uses Ollama)."""

from __future__ import annotations

import json

from kbos.evals import portability as P


def _fake(system: str, user: str) -> str:
    if system == P.PASTE_PROMPT:
        return "Building the Harbor app on Windows laptops with SQLite."             # drops offline and the budget
    if system == P.CAPSULE_PROMPT:
        return "Sure: " + json.dumps({"title": "Harbor", "items": [
            {"text": "It must work with no internet at all", "label": "constraint"},
            {"text": "Keep hosting under $40 a month total", "label": "constraint"},
            {"text": "Windows laptops in the vans", "label": "constraint"},
            {"text": "Use SQLite", "label": "decision"}, {"text": "bad", "label": "nonsense"}]})
    return "Step 1: set up Firebase. What's your budget?"


def test_cases_load_and_are_complete():
    cases = P.load_cases()
    assert len(cases) == 6 and sum(len(c["constraints"]) for c in cases) == 20
    for c in cases:
        assert c["follow_up"] and c["turns"] and all(k["name"] and k["context"] for k in c["constraints"])
        assert P.kept(c, P.transcript(c)) == [k["name"] for k in c["constraints"]]   # every constraint is in its own conversation


def test_grading_and_verdict():
    case = P.load_cases()[0]
    res = P.run(_fake, "fake", answers=True, cases=[case])
    arms = res["cases"][0]["arms"]
    assert arms["paste"]["kept"] == ["windows"] and set(arms["capsule"]["kept"]) == {"offline", "budget", "windows"}
    assert arms["capsule"]["broken"] == ["offline"] and arms["capsule"]["reasked"]
    assert arms["snapshot"]["kept"] == ["offline", "budget", "windows"]
    s = res["summary"]
    assert s["capsule"]["kept_pct"] == 100.0 and s["paste"]["moved_by_hand_words"] > s["capsule"]["moved_by_hand_words"]
    assert s["verdict"]["capsule_beats_paste_by_20"] is True and "pass" in s["verdict"]
