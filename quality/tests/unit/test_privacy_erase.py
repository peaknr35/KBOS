"""Erasing one person (M65): a preview lists everything first, the erase needs that preview's token, the person is gone
from recall, search and conversations, documents go only when you pick them, and the receipt holds no name."""

import asyncio
import json

import pytest

from kbos import privacy_erase as E
from kbos.privacy import statement

PERSON = "Dana Whitfield"


def _plant(services):
    m = services.memory
    m.remember(f"My accountant is {PERSON}", kind="fact")
    m.remember("I prefer short reports", kind="preference")
    services.knowledge.ingest_text("Meeting notes", f"# Meeting notes\n{PERSON} wants the Harbor invoices by Friday.")
    services.knowledge.ingest_text("Price sheet", "# Price sheet\nThe weekend callout fee is 180 dollars.")

    async def chat():
        from kbos.knowledge.answer import answer_stream
        return [e async for e in answer_stream(services, f"What did {PERSON} ask for?", use_web=False, notes="always")]
    asyncio.run(chat())


def test_preview_then_erase_with_its_token(services):
    _plant(services)
    pre = E.find(services, PERSON)
    assert {"memories", "conversations", "documents"} <= set(pre["found"])
    with pytest.raises(ValueError, match="preview"):
        E.erase(services, PERSON, "wrong-token")
    r = E.erase(services, PERSON, pre["token"], documents="all")
    assert r["removed"]["memories"] == 1 and r["removed"]["documents"] == 1 and r["removed"]["conversations"] >= 1
    assert PERSON not in services.memory.recall("who is my accountant").text
    assert not [h for h in services.knowledge.search("Harbor invoices Friday") if PERSON in h.text]
    assert E.find(services, PERSON)["total"] == 0
    assert "short reports" in services.memory.recall("how do I like reports").text      # nobody else's data touched
    assert services.knowledge.search("weekend callout fee")


def test_documents_stay_unless_you_pick_them_and_the_receipt_has_no_name(services):
    _plant(services)
    pre = E.find(services, PERSON)
    r = E.erase(services, PERSON, pre["token"])
    assert r["documents_kept"] and "documents" not in r["removed"]
    text = open(r["path"], encoding="utf-8").read()
    assert PERSON.lower() not in text.lower() and "Dana" not in text
    assert json.loads(text)["not_reached"]["original files"]


def test_the_statement_describes_this_install(services):
    _plant(services)
    s = statement(services)
    assert "## What is stored" in s and "memories" in s and "## What leaves this computer" in s
    assert "kbos privacy erase" in s and "kbos memory export" in s


def test_no_ai_tool_can_erase(services):
    from kbos.mcp import build_server
    names = [t.name for t in asyncio.run(build_server(services).list_tools())]
    assert not [n for n in names if "erase" in n or "privacy" in n]
