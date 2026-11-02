"""Pre-sale gate 1 (M68): business questions your documents answer always search them and come back cited, 13/13.

The Harbor fixture (quality/evals/fixtures/harbor.yaml) phrases them the ways the 2026-10-31 audit saw routing skip the
notes: a greeting first, "tell me about", "explain the", three-word queries. General questions stay general.
"""

import asyncio
from pathlib import Path

import pytest
import yaml

from kbos.knowledge import intent as I
from kbos.knowledge.answer import answer_stream

FIXTURE = yaml.safe_load((Path(__file__).parents[2] / "evals" / "fixtures" / "harbor.yaml").read_text(encoding="utf-8"))
ANSWERABLE = FIXTURE["answerable"]


@pytest.fixture
def harbor(services):
    for d in FIXTURE["documents"]:
        services.knowledge.ingest_text(d["title"], d["text"])
    I._projects.clear()
    return services


def _ask(svc, q):
    async def go():
        return [ev async for ev in answer_stream(svc, q, use_web=False, notes="auto", persist=False)]
    return asyncio.run(go())


def test_the_fixture_has_thirteen_answerable_questions():
    assert len(ANSWERABLE) == 13


@pytest.mark.parametrize("case", ANSWERABLE, ids=[c["q"] for c in ANSWERABLE])
def test_a_business_question_searches_the_documents(harbor, case):
    assert I.classify(harbor, case["q"])[0] in ("maybe", "mine")


@pytest.mark.parametrize("case", ANSWERABLE, ids=[c["q"] for c in ANSWERABLE])
def test_a_business_question_is_answered_with_a_citation(harbor, case):
    done = _ask(harbor, case["q"])[-1]
    assert done["type"] == "done" and done["mode"] == "mine", done
    assert done["citations"], done
    assert not done.get("abstained")


def test_thirteen_of_thirteen_cited(harbor):
    cited = sum(bool(_ask(harbor, c["q"])[-1].get("citations")) for c in ANSWERABLE)
    assert cited == 13


@pytest.mark.parametrize("q", FIXTURE["unanswerable"])
def test_a_general_question_stays_general(harbor, q):
    assert I.classify(harbor, q)[0] == "learn"
    assert not _ask(harbor, q)[-1].get("citations")


@pytest.mark.parametrize("q", ["Hiii", "thanks!", "hey how are you doing today?", "good morning", "tell me a joke"])
def test_small_talk_stays_small_talk_with_documents(harbor, q):
    assert I.classify(harbor, q)[0] == "chat"


def test_a_broken_search_index_still_searches(harbor):
    harbor.db.conn.execute("DROP TABLE chunks_fts")
    assert I.classify(harbor, "Who is the office manager?")[0] == "maybe"


def test_an_empty_project_list_is_not_cached(services):
    I._projects.clear()
    assert I._project_words(services) == set()
    services.knowledge.ingest_text("Plan", "# Plan\n\nKitchen.", location="D:/Harbor Plumbing/plan.md", project="Harbor Plumbing")
    assert "harbor" in I._project_words(services)
