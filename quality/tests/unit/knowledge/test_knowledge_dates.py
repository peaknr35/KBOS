"""Dates in documents (M56, after Khoj): passages are indexed by the dates written in them, a question about a time
finds the passage dated then and the evidence says which date matched; an empty library says so."""

from datetime import date

from kbos.knowledge.dates import dates_in, time_span

OLD = "# Price sheet, effective 2026-03-01\nStandard office clean: 95 dollars. Deep clean: 240 dollars."
NEW = "# Price sheet, effective 2026-09-01\nStandard office clean: 110 dollars. Deep clean: 260 dollars."


def test_dates_written_out_are_read_as_spans_and_nothing_is_guessed():
    spans = dates_in("Effective 2026-03-01. Review 14 April 2026. Q3 2026 targets. March 2026 rates. Call 555-2026.")
    assert ("2026-03-01", "2026-03-01") in spans and ("2026-04-14", "2026-04-14") in spans
    assert ("2026-07-01", "2026-09-30") in spans and ("2026-03-01", "2026-03-31") in spans
    assert dates_in("Order 2025 units of part 2026-99") == []        # bare numbers and impossible dates are not dates


def test_a_question_names_its_time():
    today = date(2026, 11, 1)
    assert time_span("what did the price sheet say in March", today) == ("2026-03-01", "2026-03-31")
    assert time_span("prices last year", today) == ("2025-01-01", "2025-12-31")
    assert time_span("Q2 numbers", today) == ("2026-04-01", "2026-06-30")
    assert time_span("what is the deep clean price", today) is None


def test_the_passage_dated_in_march_wins_a_march_question(services):
    k = services.knowledge
    k.ingest_text("Price sheet (old)", OLD, source="note", source_id="old")
    k.ingest_text("Price sheet", NEW, source="note", source_id="new")
    now = k.search("What is the deep clean price?", limit=2)
    march = k.search("What was the deep clean price in March?", limit=2)
    assert march[0].title == "Price sheet (old)" and march[0].dated.startswith("2026-03")
    assert not now[0].dated                                           # no time in the question: nothing boosted
    packet = k.evidence("What was the deep clean price in March?")
    assert "(says 2026-03-01)" in packet.render()


def test_dates_follow_the_document_when_it_changes_or_goes(services):
    k = services.knowledge
    r = k.ingest_text("Price sheet", OLD, source="note", source_id="p")
    k.ingest_text("Price sheet", NEW, source="note", source_id="p")                # changed: old dates replaced
    days = [x[0] for x in services.db.conn.execute("SELECT day_from FROM chunk_dates WHERE document_id=?", (r["document_id"],))]
    assert days == ["2026-09-01"]
    k.delete_document(r["document_id"])
    assert services.db.conn.execute("SELECT COUNT(*) FROM chunk_dates").fetchone()[0] == 0


def test_older_documents_get_dates_once_with_index_dates(services):
    k = services.knowledge
    r = k.ingest_text("Price sheet", OLD, source="note", source_id="p")
    services.db.conn.execute("DELETE FROM chunk_dates")                             # as if imported before M56
    assert k.index_dates() >= 1
    assert services.db.conn.execute("SELECT COUNT(*) FROM chunk_dates WHERE document_id=?", (r["document_id"],)).fetchone()[0] == 1


def test_an_empty_library_says_so_instead_of_a_blank(services):
    p = services.knowledge.evidence("What is the weekend surcharge?")
    assert p.empty_library and "no documents have been imported yet" in p.render()
    services.knowledge.ingest_text("Price sheet", NEW, source="note", source_id="p")
    assert not services.knowledge.evidence("What is the weekend surcharge?").empty_library
