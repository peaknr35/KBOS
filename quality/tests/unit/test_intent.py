"""Small talk and general learning don't search your notes; your own things do (knowledge/intent.py)."""

import asyncio

import pytest

from kbos.knowledge import intent as I
from kbos.knowledge.answer import answer_stream


@pytest.mark.parametrize("q,mode", [
    ("Hiii", "chat"), ("hey how are you doing today?", "chat"), ("thanks!", "chat"), ("tell me a joke", "chat"),
    ("What is photosynthesis?", "learn"), ("I wanna learn about black holes", "learn"), ("explain how transformers work", "learn"),
    ("What did I decide about the database?", "mine"), ("summarize my notes on memory systems", "mine"),
    ("where is the invoice", "mine"), ("what is in my notes?", "mine"), ("andon plan details for the line", "maybe"),
])
def test_classify(services, q, mode):
    assert I.classify(services, q)[0] == mode


def test_a_project_name_counts_as_your_own_work(services):
    services.knowledge.ingest_text("Plan", "# Plan\n\nKitchen layout.", location="D:/Northwind Bakery/plan.md", project="Northwind Bakery")
    I._projects.clear()
    assert I.classify(services, "what are the plans for Northwind")[0] == "mine"
    assert I.classify(services, "good morning kbos")[0] == "chat"                 # greeting the assistant isn't a project


def test_overrides_and_follow_ups(services):
    assert I.classify(services, "Hiii", notes="always")[0] == "mine"
    assert I.classify(services, "where is the invoice", notes="never")[0] == "chat"
    hist = [{"role": "user", "content": "my plan?"}, {"role": "assistant", "content": "Step one [S1]."}]
    assert I.classify(services, "and the second one?", hist)[0] == "mine"


def _run(services, q, notes="auto"):
    async def go():
        return [ev async for ev in answer_stream(services, q, use_web=False, notes=notes)]
    return asyncio.run(go())


def test_small_talk_never_shows_your_notes(services):
    services.knowledge.ingest_text("Birthday", "# Birthday\n\nHiii it's my birthday, asking ten people for school fees.")
    evs = _run(services, "Hiii")
    done = evs[-1]
    assert done["type"] == "done" and done["mode"] == "chat" and done["citations"] == []
    assert not any(e["type"] == "sources" for e in evs)                          # no passage cards, no memory dredging
    assert not any("Searching your notes" in e.get("message", "") for e in evs)


def test_the_button_searches_your_notes(services):
    services.knowledge.ingest_text("Birthday", "# Birthday\n\nHiii it's my birthday, asking ten people for school fees.")
    evs = _run(services, "Hiii", notes="always")
    assert any(e["type"] == "sources" for e in evs) and evs[-1]["mode"] == "mine"


# ---------------- audit 2026-10-31: plain fact questions your notes answer must search them ----------------

HARBOR = {"Pricing": "# Pricing\n\nWeekend emergency callout: $180 flat. Weekday callout: $120.",
          "Handbook": "# Handbook\n\nOffice hours are 7am to 5pm. The office manager is Dana Ruiz.",
          "Vendors": "# Vendors\n\nThe Granite contract renews on March 1, 2027."}


@pytest.mark.parametrize("q", ["Who is the office manager?", "What are the office hours?", "What does a weekday callout cost?",
                               "When does the contract renew?", "What does a weekend emergency callout cost?"])
def test_a_fact_your_notes_hold_is_searched(services, q):
    for t, x in HARBOR.items():
        services.knowledge.ingest_text(t, x)
    assert I.classify(services, q)[0] == "maybe"


@pytest.mark.parametrize("q", ["What is photosynthesis?", "Who was Napoleon?", "What is a callout fee in general?",
                               "explain what an office manager does"])
def test_general_questions_stay_general_even_with_notes(services, q):
    for t, x in HARBOR.items():
        services.knowledge.ingest_text(t, x)
    assert I.classify(services, q)[0] == "learn"


def test_the_office_manager_answer_cites_the_handbook(services):
    for t, x in HARBOR.items():
        services.knowledge.ingest_text(t, x)
    done = _run(services, "Who is the office manager?")[-1]
    assert done["type"] == "done" and done["citations"] and "Dana" in done["answer"]
