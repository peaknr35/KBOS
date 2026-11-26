"""Questions, requests, reactions and pasted rules are never stored as preferences (real prompts from a chat export)."""

from __future__ import annotations

import pytest

from kbos.memory.metamemory.admission import classify
from kbos.memory.semantic.importers import THIRD_PERSON_PREF

NOT_PREFERENCES = [
    "so based of what you know about i want create me 12moth plan, roadmap, todo list in the those 12months",
    "im on console, what are some the best bindings for this game",
    "i want to put my docker container on my laptop to get set up twin gate How do i do that",
    "i want to become neurosurgeon im not in med school rn but what some skills can i teach myself",
    "i really like this website https://example.com are there any other websites like this",
    "I really like this plan.",
    "No, I hate it.",
    "- Never use lists, instead always use text or tables",
    "→ Always use specific numbers in every answer",
    "You MUST NEVER use lists in your reply.",
    "Never use `any` in the code — use unknown instead",
    "I like " + "very long pasted context " * 12,
]


@pytest.mark.parametrize("text", NOT_PREFERENCES)
def test_requests_and_pastes_are_not_preferences(text):
    cand = classify(text)
    assert cand is None or cand.kind != "preference"


@pytest.mark.parametrize("text", ["I really prefer bullet points over long paragraphs.", "I'd rather hear the hard truth than comfort.",
                                  "Please always reply in plain English without jargon.", "I want reports to be very short from now on."])
def test_stated_preferences_still_count(text):
    assert classify(text).kind == "preference"


def test_assistant_written_goals_are_not_preferences():
    assert THIRD_PERSON_PREF.match("The user prefers direct, straight-to-the-point responses.")
    assert THIRD_PERSON_PREF.match("The user wants work-process interviews to stay focused on one task.")
    assert not THIRD_PERSON_PREF.match("The user wants to build a desktop OBD2 diagnostics app.")
