"""The task-definition gate: a spec is ready to delegate only with a done-state, constraints, named questions, a small scope."""

from __future__ import annotations

from kbos.runtime.schemas import delegatable, parse_spec, render_spec

READY = ("# FTS5 ranking\n\n**Objective:** Explain ranking.\n\n**Deliverable:** brief\n\n"
         "**Done when:** the bm25 formula is explained with one cited source.\n\n"
         "## Research questions\n- How does FTS5 rank results?\n\n## Constraints\n- Notes only.\n")


def test_a_bare_spec_bounces_with_what_is_missing():
    missing = delegatable("# Improve the landing page\n")
    assert len(missing) == 3
    assert any("Done when" in m for m in missing) and any("Constraints" in m for m in missing)
    assert any("Research questions" in m for m in missing)


def test_a_complete_spec_is_delegatable():
    assert delegatable(READY) == []


def test_too_many_questions_must_be_split():
    big = READY.replace("- How does FTS5 rank results?", "\n".join(f"- question {i}" for i in range(6)))
    assert any("smaller scope" in m for m in delegatable(big))


def test_done_when_and_rubrics_round_trip():
    spec = parse_spec(READY.replace("## Research questions", "**Rubrics:** voice, publish-safety\n\n## Research questions"))
    assert spec["done_when"].startswith("the bm25 formula")
    assert spec["rubrics"] == ["voice", "publish-safety"]
    again = parse_spec(render_spec(spec))
    assert again["done_when"] == spec["done_when"] and again["rubrics"] == spec["rubrics"]


async def test_a_drafted_spec_passes_the_gate(services):
    from kbos.runtime.director import brainstorm
    assert delegatable(await brainstorm(services, "Research local LLM runtimes")) == []
