"""The business vocabulary (M31): one official name per term, synonyms that resolve to it, scopes that never leak,
named relations checked against the schema, proposals that wait with their reason, and a model pass that only sees
the retrieved part of the glossary."""

from __future__ import annotations

import pytest

from kbos.vocab import query_variants, store, tagger
from kbos.vocab.validate import VocabError, relation_problem

GLOSSARY = {"scope": "global", "terms": [
    {"pref_label": "CRM", "alt_labels": ["Salesforce", "customer system"], "type": "application-component",
     "definition": "Holds customers and deals.", "links": {"serves": ["Order Fulfilment"]}},
    {"pref_label": "Order Fulfilment", "alt_labels": ["order processing"], "type": "business-process",
     "links": {"accesses": ["Order Record"]}},
    {"pref_label": "Order Record", "type": "data-object"},
]}


def test_synonyms_resolve_to_the_official_term(services):
    conn = services.db.conn
    r = store.import_glossary(conn, GLOSSARY)
    assert r["terms"] == 3 and r["refused"] == []
    assert store.resolve(conn, "salesforce")["pref_label"] == "CRM"
    assert store.resolve(conn, "Order-Processing")["pref_label"] == "Order Fulfilment"     # case and hyphens don't matter
    with pytest.raises(VocabError, match="already means"):                                # one label, one meaning
        store.add(conn, "Customer Database", "data-object", alt_labels=["Salesforce"])
    out = store.export_glossary(conn)
    crm = next(t for t in out["terms"] if t["pref_label"] == "CRM")
    assert crm["links"] == {"serves": ["Order Fulfilment"]} and out["schema_version"] >= 1


def test_one_clients_terms_never_reach_another(services):
    conn = services.db.conn
    store.add(conn, "Customer 360", "application-component", "client:acme", alt_labels=["C360"])
    assert store.resolve(conn, "C360", "client:acme")["scope"] == "client:acme"
    assert store.resolve(conn, "C360", "client:globex") is None
    assert store.resolve(conn, "C360") is None                                           # nor the global vocabulary
    other = store.add(conn, "Customer 360", "business-service", "client:globex")         # same name, other meaning
    assert other["type"] == "business-service" and store.resolve(conn, "customer 360", "client:acme")["type"] == "application-component"
    a, g = store.resolve(conn, "customer 360", "client:acme"), store.resolve(conn, "customer 360", "client:globex")
    with pytest.raises(VocabError, match="belongs to"):
        store.link(conn, a["id"], "serves", g["id"])


def test_relations_are_checked_against_the_schema(services):
    conn = services.db.conn
    store.import_glossary(conn, GLOSSARY)
    rec, crm = store.resolve(conn, "Order Record"), store.resolve(conn, "CRM")
    with pytest.raises(VocabError, match="can't"):                                       # a data object doesn't serve
        store.link(conn, rec["id"], "serves", crm["id"])
    with pytest.raises(VocabError, match="not a named relation"):
        store.link(conn, crm["id"], "loves", rec["id"])
    assert relation_problem("accesses", "application-component", "data-object") is None
    bad = {"terms": [{"pref_label": "Order Record", "type": "data-object", "links": {"triggers": ["CRM"]}}]}
    assert "can't" in store.import_glossary(conn, bad)["refused"][0]["why"]


def test_import_tags_documents_and_proposes_unknown_names_with_why(services):
    conn, k = services.db.conn, services.knowledge
    store.import_glossary(conn, GLOSSARY)
    r = k.ingest_text("Sales SOP", "# Sales SOP\n\nEvery deal is logged in Salesforce. The Returns Process starts when a "
                      "customer calls. The Returns Process ends with a refund.\n")
    tags = r["vocabulary"]
    assert tags["terms"] == 1 and "Returns Process" in tags["proposed"]
    links = store.links_for(conn, document_id=r["document_id"])
    assert [(x["term"], x["provenance"]) for x in links] == [("CRM", "EXTRACTED")]
    p = store.resolve(conn, "Returns Process") or next(t for t in store.to_review(conn) if t["pref_label"] == "Returns Process")
    assert p["status"] == "proposed" and p["type"] == "business-process"
    ex = p["examples"][0]
    assert ex["document_id"] == r["document_id"] and "Returns Process" in ex["sentence"] and "process" in ex["why"]
    store.set_status(conn, p["id"], "active")                      # approving re-tags where it was seen
    assert tagger.retag_term(conn, services.settings, p["id"]) == 1
    assert {x["term"] for x in store.links_for(conn, document_id=r["document_id"])} == {"CRM", "Returns Process"}


def test_frontmatter_links_are_stored_or_refused(services):
    conn, k = services.db.conn, services.knowledge
    store.import_glossary(conn, GLOSSARY)
    r = k.ingest_text("Order Fulfilment", "---\nterm: Order Fulfilment\naccesses: \"[[Order Record]]\"\ntriggers: \"[[CRM]]\"\n---\n"
                      "# Order Fulfilment\n\nPick, pack and ship.\n")
    t = r["vocabulary"]
    assert t["links"] == 1 and "can't" in t["refused"][0]["why"]


def test_synonyms_widen_search(services):
    conn, k = services.db.conn, services.knowledge
    store.import_glossary(conn, GLOSSARY)
    k.ingest_text("Pipeline notes", "# Pipeline notes\n\nThe CRM pipeline review happens every Friday.")
    assert "CRM pipeline review" in query_variants(conn, "salesforce pipeline review")
    assert any(h.title == "Pipeline notes" for h in k.search("salesforce pipeline review"))


async def test_the_model_only_sees_the_retrieved_glossary(services, settings):
    conn, k = services.db.conn, services.knowledge
    store.import_glossary(conn, GLOSSARY)
    for i in range(30):
        store.add(conn, f"Unrelated Thing {i}", "concept", definition=f"glacier tours number {i}")
    r = k.ingest_text("Deal desk", "# Deal desk\n\nCustomers and deals are reviewed weekly; the deals list is kept current.")
    seen = {}
    real = services.provider

    def spy(name=None, byok=None):
        p = real(name, byok)
        orig = p.complete

        async def complete(req):
            seen["prompt"] = req.messages[0]["content"]
            return await orig(req)
        p.complete = complete
        return p
    services.provider = spy
    out = await tagger.infer_document(services, r["document_id"])
    assert out["glossary_shown"] >= 1 and "CRM" in seen["prompt"] and "Unrelated Thing" not in seen["prompt"]


def test_vocabulary_graph_keeps_provenance(services):
    from kbos.vocab.graph import build
    conn = services.db.conn
    store.import_glossary(conn, GLOSSARY)
    services.knowledge.ingest_text("SOP", "# SOP\n\nThe CRM is used daily.")
    r = build(services)
    import json
    from pathlib import Path
    g = json.loads((Path(r["out"]) / "graph.json").read_text(encoding="utf-8"))
    types = {e["type"] for e in g["edges"]}
    assert {"serves", "accesses", "tagged_with"} <= types and all(e["provenance"] == "EXTRACTED" for e in g["edges"])


def test_wiki_pages_take_the_official_name_and_aliases(services):
    store.import_glossary(services.db.conn, GLOSSARY)
    page = services.wiki.write_page("Salesforce", "entity", "Where deals live.", "Deals and customers.", ["doc_x"])
    assert page["title"] == "CRM"
    text = __import__("pathlib").Path(page["path"]).read_text(encoding="utf-8")
    assert "aliases:" in text and "Salesforce" in text and "term_type: application-component" in text
