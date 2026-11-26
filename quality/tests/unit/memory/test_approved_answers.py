"""Approved answers (M57): an answer you signed off is given again (in other words too), labelled as yours, until a
document it cites changes; only a person approves (no MCP tool can)."""

from kbos.knowledge import approved
from kbos.knowledge.answer import answer_stream

DOC = "# Price sheet\nThe weekend callout fee is 180 dollars, starting November 1."


async def _ask(svc, q):
    events = [e async for e in answer_stream(svc, q, use_web=False, notes="always")]
    return next(e for e in events if e["type"] == "done")


async def test_an_approved_answer_is_given_again_in_other_words(services):
    conn = services.db.conn
    item = approved.approve(conn, approved.propose(conn, "What is the weekend callout fee?", "180 dollars flat.")["id"])
    done = await _ask(services, "weekend callout fee, how much?")
    assert done.get("approved") and "180 dollars flat." in done["answer"] and "Approved by you" in done["answer"]
    assert done["usage"]["tokens_in"] == 0                                 # nothing was sent to a model
    assert done["context"]["approved_answer"] == item["id"]
    other = await _ask(services, "Who supplies our pipes?")
    assert not other.get("approved")


async def test_a_changed_source_means_a_recheck_not_a_stale_answer(services):
    conn, k = services.db.conn, services.knowledge
    k.ingest_text("Price sheet", DOC, source="note", source_id="prices")
    first = await _ask(services, "What is the weekend callout fee?")
    assert first["citations"] and first["answer_id"]
    item = approved.approve(conn, approved.from_answer(conn, first["answer_id"])["id"])
    assert item["citations"] and item["doc_hashes"]
    assert (await _ask(services, "What is the weekend callout fee?")).get("approved")
    k.ingest_text("Price sheet", DOC.replace("180", "200"), source="note", source_id="prices")      # the source changed
    again = await _ask(services, "What is the weekend callout fee?")
    assert not again.get("approved")
    assert approved.listing(conn, "approved")[0]["stale"]


def test_approving_a_new_answer_retires_the_old_one(services):
    conn = services.db.conn
    old = approved.approve(conn, approved.propose(conn, "What is the weekend callout fee?", "150 dollars.")["id"])
    new = approved.approve(conn, approved.propose(conn, "What's the weekend callout fee?", "180 dollars.")["id"])
    assert approved.get(conn, old["id"])["status"] == "retired" and new["status"] == "approved"


async def test_ai_tools_can_read_approved_answers_but_never_approve(services):
    from mcp import Client

    from kbos.mcp import build_server
    conn = services.db.conn
    approved.propose(conn, "What is the weekend callout fee?", "180 dollars.")
    async with Client(build_server(services)) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
        got = "\n".join(x.text for x in (await c.call_tool("approved_answers", {"status": ""})).content)
    assert "proposed" in got and tools["approved_answers"].annotations.read_only_hint is True
    assert not any("approve" in n and n != "approved_answers" for n in tools)
