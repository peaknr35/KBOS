"""Golden set: real questions about your own library, answered from the real database (no web, nothing written)."""

from __future__ import annotations

from kbos.evals import golden


def library(svc):
    svc.knowledge.ingest_text("Steering group charter", "# Steering group\n\nThe steering group meets on the first Monday of each month.")
    svc.knowledge.ingest_text("Release checklist", "# Release\n\nEvery release needs a signed changelog and a rollback plan.")


async def test_golden_run_grades_document_facts_and_abstention(services):
    library(services)
    s = services.settings
    golden.add(s, "When does the steering group meet?", docs=["Steering group"], facts=["first Monday"])
    golden.add(s, "What does every release need?", docs=["Steering group"], facts=["rollback plan"])     # wrong doc on purpose
    golden.add(s, "What is the capital of Mars?", abstain=True)
    assert golden.path(s).parent == s.data_dir / "evals"                       # private: under data/, never in the repo
    rep = await golden.run(services)
    by = {r["case_id"]: r for r in rep["results"]}
    assert by["g01"]["passed"]
    assert not by["g02"]["passed"] and any(c["grader"] == "right_document" and not c["passed"] for c in by["g02"]["detail"]["checks"])
    assert by["g03"]["passed"]                                                 # nothing in the notes: abstaining is right
    assert rep["summary"]["cases"] == 3 and rep["label"] == "golden"
    assert services.db.conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] == 0   # nothing archived
    again = await golden.run(services)
    assert again["diff"]["against"] == rep["id"]


def test_draft_proposes_questions_from_your_documents(services):
    library(services)
    drafts = golden.draft(services, n=5, seed=1)
    assert len(drafts) == 2 and all(d["docs"] and d["question"].endswith("?") for d in drafts)
