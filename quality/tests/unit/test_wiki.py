"""LLM Wiki: pages, index, log, graph, lint, compile (fake model — no network), answers, and clickable brain items."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.providers.base import Completion
from kbos.services import Services
from tests.conftest import make_settings


class FakeLLM:
    def __init__(self, reply: dict | str):
        self.reply = reply if isinstance(reply, str) else json.dumps(reply)
        self.requests = []

    async def complete(self, req):
        self.requests.append(req)
        return Completion(text=self.reply, provider="fake", model="fake-1", tokens_in=900, tokens_out=300, cost_usd=0.002)


def svc_for(tmp_path, llm=None) -> Services:
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    if llm:
        svc.provider = lambda *a, **k: llm
    return svc


REPLY = {
    "source_page": {"title": "ignored", "summary": "Booking system brief for Acme Kitchen.",
                    "body": "Covers the booking flow. See [[Acme Kitchen]] and [[Online Booking]]."},
    "pages": [
        {"title": "Acme Kitchen", "type": "project", "summary": "First client website.",
         "body": "Kitchen showroom site with [[Online Booking]] (from [[Brief]])."},
        {"title": "Online Booking", "type": "concept", "summary": "Customers book consultations online.",
         "body": "Slots are 45 minutes. Used by [[Acme Kitchen]]."},
    ],
    "contradictions": ["Brief says 45-minute slots; [[Old Notes]] said 30."],
    "takeaways": ["Bookings are online"],
}


async def test_compile_writes_linked_pages_index_log_and_skips_unchanged(tmp_path):
    llm = FakeLLM(REPLY)
    svc = svc_for(tmp_path, llm)
    doc = svc.knowledge.ingest_text("Brief", "# Brief\n\nThe Acme Kitchen booking flow uses 45 minute consultation slots.")
    from kbos.wiki.compile import compile_document

    r = await compile_document(svc, doc["document_id"])
    assert r["status"] == "compiled" and r["source_page"] == "Brief"
    assert {p["title"] for p in r["pages"]} == {"Acme Kitchen", "Online Booking"}
    w = svc.wiki
    assert (w.root / "sources" / "brief.md").exists() and (w.root / "projects" / "acme-kitchen.md").exists()
    assert (w.root / "SCHEMA.md").exists()
    assert "[[Online Booking]]" in (w.root / "index.md").read_text(encoding="utf-8")
    log = w.log_entries()
    assert log[0]["op"] == "ingest" and "contradiction" in log[0]["detail"]
    # the source is data inside <source>, and the schema is in the system prompt
    req = llm.requests[0]
    assert "<source" in req.messages[0]["content"] and "Wiki schema" in req.system and req.json_mode
    # graph + backlinks
    g = w.graph()
    assert ["online-booking", "acme-kitchen"] in g["edges"]
    assert any(b["slug"] == "brief" for b in w.page("Acme Kitchen")["backlinks"])
    # second compile of the same unchanged source: no model call
    again = await compile_document(svc, doc["document_id"])
    assert again["status"] == "unchanged" and len(llm.requests) == 1
    # usage is logged so the brain/metabolism counts the cost
    usage = svc.db.conn.execute("SELECT data FROM events WHERE type='usage'").fetchone()[0]
    assert json.loads(usage)["persona"] == "wiki"


async def test_wiki_pages_lead_the_evidence_and_are_labelled(tmp_path):
    svc = svc_for(tmp_path, FakeLLM(REPLY))
    doc = svc.knowledge.ingest_text("Brief", "# Brief\n\nThe Acme Kitchen booking flow uses 45 minute consultation slots.")
    from kbos.wiki.compile import compile_document
    await compile_document(svc, doc["document_id"])
    packet = svc.knowledge.evidence("How long are online booking slots?")
    assert packet.items[0].collection == "wiki" and packet.strong
    assert "WIKI PAGE" in packet.render()


async def test_unusable_model_reply_still_files_a_source_page(tmp_path):
    svc = svc_for(tmp_path, FakeLLM("sorry, I can't do JSON"))
    doc = svc.knowledge.ingest_text("Meeting", "# Meeting\n\nWe chose Postgres for the ledger.")
    from kbos.wiki.compile import compile_document
    r = await compile_document(svc, doc["document_id"])
    assert r["status"] == "compiled" and r["pages"] == []
    assert "Postgres" in svc.wiki.page("Meeting")["body"]


async def test_reference_source_page_keeps_reference_label(tmp_path):
    svc = svc_for(tmp_path, FakeLLM(REPLY))
    doc = svc.knowledge.ingest_text("Other repo", "# Other repo\n\nA booking system built by someone else.", collection="reference")
    from kbos.wiki.compile import compile_document
    await compile_document(svc, doc["document_id"])
    row = svc.db.conn.execute("SELECT collection FROM documents WHERE source='wiki' AND source_id='other-repo'").fetchone()
    assert row[0] == "reference"
    assert "not the user's own work" in svc.wiki.page("Other repo")["body"]


def test_lint_finds_missing_orphan_unsourced_and_stale(tmp_path):
    svc = svc_for(tmp_path)
    w = svc.wiki
    doc = svc.knowledge.ingest_text("Spec", "# Spec\n\nv1")
    w.write_page("Spec", "source", "s", "Mentions [[Ghost Page]] and [[Alpha]].", [doc["document_id"]], source_hash="old-hash")
    w.write_page("Alpha", "concept", "a", "Alpha concept.", [doc["document_id"]])
    w.write_page("Lonely", "concept", "l", "No one links here.")
    issues = w.lint()
    assert issues["missing_pages"][0]["title"] == "Ghost Page"
    assert "Lonely" in issues["orphans"] and "Alpha" not in issues["orphans"]
    assert "Lonely" in issues["unsourced"]
    assert "Spec" in issues["stale"]


def test_file_answer_and_folder_import_skips_wiki(tmp_path):
    svc = svc_for(tmp_path)
    page = svc.wiki.file_answer("What database does the ledger use?", "Postgres [S1].",
                                [{"id": "S1", "title": "Meeting", "document_id": "doc_x", "collection": "main", "location": "a.md"}])
    assert page["type"] == "answer" and page["sources"] == ["doc_x"]
    stats = svc.knowledge.ingest_path(tmp_path)  # the wiki folder lives under tmp_path: must not be re-imported as notes
    assert stats["files"] == 0


def test_clicking_a_neuron_opens_the_real_item(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = svc_for(tmp_path)
    svc.knowledge.ingest_text("Brief", "# Brief\n\nBooking flow details.")
    svc.wiki.write_page("Online Booking", "concept", "How bookings work", "Slots are 45 minutes.")
    svc.memory.remember("I prefer short answers", kind="preference")
    c = TestClient(create_app(svc))
    assert c.get("/api/brain").json()["wiki_pages"] == 1
    first = c.get("/api/brain/item", params={"region": "temporal", "n": 0, "of": 2}).json()
    assert first["kind"] == "wiki" and first["ref"] == "online-booking"   # wiki pages come first
    second = c.get("/api/brain/item", params={"region": "temporal", "n": 1, "of": 2}).json()
    assert second["kind"] == "doc" and "Booking flow" in second["body"] and second["meta"]["collection"] == "main"
    mem = c.get("/api/brain/item", params={"region": "hippocampus", "n": 0, "of": 1}).json()
    assert mem["kind"] == "memory" and "short answers" in mem["body"]
    assert c.get("/api/brain/item", params={"region": "prefrontal", "n": 0, "of": 1}).status_code == 404
    page = c.get("/api/wiki/page", params={"ref": "online-booking"}).json()
    assert page["title"] == "Online Booking"
