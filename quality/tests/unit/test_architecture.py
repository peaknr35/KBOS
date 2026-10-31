"""M53: the architecture map — parts from the code, links from imports, reasons only from what's written down."""

from kbos.cli import architecture as A


def test_every_package_is_a_part_with_its_imports():
    ps = A.parts()
    assert {"memory", "knowledge", "runtime", "providers"} <= set(ps)
    e = A.edges()
    assert e[("runtime", "storage")] > 0 and all(a != b for a, b in e)


def test_reasons_come_from_adrs_and_milestones_never_invented():
    assert any("ADR 0004" in r for r in A.reasons("judge"))                    # the judge decision names judge/
    assert any("M43" in r for r in A.reasons("security"))                      # the milestone that built it
    assert A.reasons("contextlab") and not any("M34" in r for r in A.reasons("context"))   # context-lab is not context/


def test_the_map_lists_every_part_and_flags_the_unexplained(monkeypatch):
    monkeypatch.setattr(A, "reasons", lambda p: [] if p == "neuro" else ["[ADR 0001](x)"])
    text = A.render()
    assert "```mermaid" in text and "| `neuro/` |" in text and "no recorded reason" in text
    assert A.unexplained() == ["neuro"]
