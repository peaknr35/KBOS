"""Evidence that covers the question (M32): passages are picked for what they add (Recall What Is Missing), repeats
make room for complementary passages, uncovered terms are reported, and a wiki page plus its source is one source."""

from __future__ import annotations

from kbos.knowledge.evidence import build_packet
from kbos.knowledge.search import Hit


def _hit(i, text, doc=None, score=1.0):
    return Hit(i, doc or f"doc{i}", f"Note {i}", "", text, f"note{i}.md", "note", "2026-10-01", score=score, coverage=0.5)


def test_repeats_give_way_to_complementary_passages():
    hits = [_hit(1, "Deborah's father taught her to sail on the lake every summer."),
            _hit(2, "Every summer Deborah's father taught her to sail on the lake."),          # the same fact again
            _hit(3, "Deborah's father loved the lake and taught her to sail each summer."),
            _hit(4, "Her friend Karlie joined the sailing club in May.")]
    p = build_packet(hits, 2000, 2, 0.3, terms=["deborah", "father", "sail", "karlie"])
    assert [i.chunk_id for i in p.items] == [1, 4] and p.missing == []


def test_uncovered_terms_are_reported_but_filler_is_not():
    p = build_packet([_hit(1, "The office is in York, near the station.")], 2000, 4, 0.3,
                     terms=["office", "parking", "fee", "right", "now"])
    assert p.missing == ["parking", "fee"] and "Not found in these passages: parking, fee" in p.render()


def test_a_wiki_page_that_only_repeats_its_source_is_dropped(services):
    k, w = services.knowledge, services.wiki
    src = k.ingest_text("Pricing sheet", "# Pricing sheet\n\nEmergency callouts cost 180 dollars on weekends.")
    w.write_page("Emergency callouts", "concept", "Weekend price.", "Emergency callouts cost 180 dollars on weekends "
                 "(from [[Pricing sheet]]).", [src["document_id"]])
    p = k.evidence("what do emergency callouts cost on weekends")
    assert [i.collection for i in p.items].count("wiki") == 0 and p.dropped_echoes == 1
    assert [i.id for i in p.items] == [f"S{n}" for n in range(1, len(p.items) + 1)]


def test_a_wiki_page_that_adds_something_stays_labelled_as_the_same_source(services):
    k, w = services.knowledge, services.wiki
    src = k.ingest_text("Pricing sheet", "# Pricing sheet\n\nEmergency callouts cost 180 dollars on weekends.")
    w.write_page("Emergency callouts", "concept", "Weekend price and who answers.", "Emergency callouts cost 180 dollars on "
                 "weekends; the duty plumber answers them (from [[Pricing sheet]]).", [src["document_id"]])
    p = k.evidence("emergency callouts weekends duty plumber")
    page = next(i for i in p.items if i.collection == "wiki")
    assert page.echo_of and "the same source, not extra confirmation" in p.render()
