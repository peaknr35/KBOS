"""Rubrics: files in factory/rubrics/ are the grading spec, on demand (`kbos grade`) and inside the verifier."""

from __future__ import annotations

import pytest

from kbos.runtime import rubrics


def test_the_shipped_rubrics_load_and_keep_their_output_contract():
    names = rubrics.list_rubrics()
    assert {"task-definition", "completeness", "principles", "voice", "publish-safety"} <= set(names)
    assert "CONTEXT" not in names
    for n in names:
        assert "## Output contract" in rubrics.load(n)


def test_unknown_rubric_names_what_exists():
    with pytest.raises(KeyError, match="voice"):
        rubrics.load("nope")


def test_verifier_section_only_mentions_hold_for_publish_safety():
    assert "hold" not in rubrics.verifier_section(["voice"]).lower().split("rubric: voice")[0]
    assert '"hold"' in rubrics.verifier_section(["voice", "publish-safety"])
    assert rubrics.verifier_section(["nope"]) == ""


async def test_grade_sends_rubric_and_deliverable(services):
    out = await rubrics.grade(services, "voice", "We leverage seamless synergy.")
    assert out   # the stub answers; a real model follows the rubric's output contract
