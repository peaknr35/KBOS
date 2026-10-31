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
    assert "concepts/_index/o.md" in (w.root / "index.md").read_text(encoding="utf-8")      # the hub links the shard
    assert "[[Online Booking]]" in (w.root / "concepts" / "_index" / "o.md").read_text(encoding="utf-8")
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


def test_build_command_passes_concurrency_and_cap(monkeypatch, tmp_path):
    """`kbos wiki build --concurrency N --max-cost X --skip F` reaches the build unchanged (default 4 at a time)."""
    from kbos.cli import main as cli
    from kbos.services import Services
    from kbos.wiki import compile as wc
    from tests.conftest import make_settings
    seen = []

    async def fake_build(svc, max_cost=5.0, phases="AB", per_project=5, concurrency=4, skip=()):
        seen.append((max_cost, phases, concurrency, skip))
        return {"compiled": 0, "failed": 0, "cost_usd": 0.0}
    monkeypatch.setattr(wc, "build", fake_build)
    monkeypatch.setattr(cli, "_svc", lambda: Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite"))
    cli.main(["wiki", "build", "--phases", "B", "--max-cost", "39.97", "--concurrency", "10", "--skip", "E:/a", "--skip", "E:/b"])
    cli.main(["wiki", "build"])
    assert seen == [(39.97, "B", 10, ("E:/a", "E:/b")), (5.0, "AB", 4, ())]


def test_build_skip_folders():
    """--skip leaves out sources under a folder (case and slash insensitive); * stays inside one folder name."""
    from kbos.wiki.compile import skipped
    skip = ("D:/Notes/old project/vendor/Git", r"D:\Work\vendor-skills-*")
    assert skipped(r"D:\Notes\old project\vendor\Git\usr\share\help.txt", skip)
    assert skipped(r"d:\notes\OLD PROJECT\vendor\git\a.md", skip)
    assert not skipped(r"D:\Notes\old project\vendor\GitHub notes\a.md", skip)       # a different folder
    assert skipped(r"D:\Work\vendor-skills-pms\vendor-skills-pms\files\x.md", skip)
    assert not skipped(r"D:\Work\my-own-skills\x.md", skip)
    assert not skipped(r"D:\Work\vendor-skills-notes.md", skip)                          # a file, not a folder
    assert not skipped("", skip) and not skipped(r"E:\anything\a.md", ())


def test_for_document_map_matches_a_full_scan(services):
    """The document -> source-page map gives exactly what scanning every page file gives, also after new writes."""
    w = services.wiki

    def scan(doc_id):
        return next((p["slug"] for p in w.pages() if p["type"] == "source" and doc_id in p["sources"]), None)

    w.write_page("Zeta notes", "source", "z", "body", sources=["doc_1"])
    assert w.for_document("doc_1")["slug"] == scan("doc_1") == "zeta-notes"
    w.write_page("Alpha notes", "source", "a", "body", sources=["doc_1", "doc_2"])   # sorts first: now wins doc_1
    w.write_page("Ideas", "concept", "c", "body", sources=["doc_3"])                 # not a source page
    for d in ("doc_1", "doc_2", "doc_3", "doc_404"):
        got = w.for_document(d)
        assert (got["slug"] if got else None) == scan(d), d
    assert w.for_document("doc_1", wait=False)["slug"] == "alpha-notes"


def test_for_document_never_blocks_the_reader(services):
    """wait=False returns at once before the map exists (None), then the background build fills it."""
    import time
    w = services.wiki
    w.write_page("Beta notes", "source", "b", "body", sources=["doc_9"])
    w._by_doc = None                                                   # as in a freshly started server
    assert w.for_document("doc_9", wait=False) is None
    for _ in range(100):
        if w._by_doc is not None:
            break
        time.sleep(0.02)
    assert w.for_document("doc_9", wait=False)["slug"] == "beta-notes"


def test_graph_order_matches_the_brain_index(services, monkeypatch):
    """/api/wiki/graph `order` lists wiki pages in the brain's Knowledge order, so edges_idx and a page opened from the
    Wiki screen land on the same neuron."""
    from fastapi.testclient import TestClient
    from kbos.api.app import create_app
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    w = services.wiki
    w.write_page("Alpha", "concept", "a", "Links to [[Beta]].")
    w.write_page("Beta", "concept", "b", "Links to [[Alpha]] and [[Gamma]].")
    w.write_page("Gamma", "project", "c", "No links.")
    g = TestClient(create_app(services)).get("/api/wiki/graph").json()
    brain = [r[0] for r in services.db.conn.execute(
        "SELECT source_id FROM documents WHERE source='wiki' ORDER BY ingested_at DESC, id")]
    assert g["order"] == brain and sorted(g["order"]) == ["alpha", "beta", "gamma"]
    pos = {s: i for i, s in enumerate(g["order"])}
    assert sorted(map(tuple, g["edges_idx"])) == sorted((pos[a], pos[b]) for a, b in g["edges"])


def test_page_cache_matches_a_fresh_parse_and_survives_a_restart(services, tmp_path, monkeypatch):
    """pages() from the on-disk cache equals parsing every file; a new process reads the cache instead of the files,
    and still notices a page that changed."""
    import time
    from pathlib import Path
    from kbos.wiki import Wiki
    w = services.wiki
    w.write_page("Alpha", "concept", "a", "Links to [[Beta]].")
    w.write_page("Beta", "project", "b", "Body of beta.")
    cache = tmp_path / "wiki-cache.json"
    first = Wiki(w.root, w.knowledge, cache_file=cache)
    listed = first.pages()
    first._save_meta_cache(force=True)
    fresh = [dict(p) for p in (Wiki(w.root, w.knowledge)._parse(Path(x["path"])) for x in listed)]
    for f in fresh:
        f.pop("body")
    assert listed == fresh
    second = Wiki(w.root, w.knowledge, cache_file=cache)
    parsed = []
    real = second._parse
    monkeypatch.setattr(second, "_parse", lambda f: parsed.append(f.stem) or real(f))
    assert second.pages() == listed and parsed == []                    # nothing re-parsed after a restart
    time.sleep(0.01)
    w.write_page("Beta", "project", "b2", "Changed body, now with [[Alpha]].")
    again = {x["slug"]: x for x in second.pages()}
    assert parsed == ["beta"] and again["beta"]["summary"] == "b2" and again["beta"]["links"] == ["Alpha"]


def test_find_and_read_see_this_process_writes(services):
    w = services.wiki
    w.pages()                                                            # a listing is now fresh (reused for NAMES_TTL)
    w.write_page("Gamma Ray Notes", "concept", "g", "Gamma body.")
    assert w.find("gamma ray notes") is not None and w.find("Gamma-Ray-Notes") is not None
    full = w.page("Gamma Ray Notes")
    light = w.read("Gamma Ray Notes")
    assert light["body"] == full["body"] and light["title"] == full["title"] and "backlinks" not in light
    assert w.read("No Such Page") is None


def test_wiki_build_lets_a_waiting_job_run_between_sources(services, monkeypatch):
    """Mid-build, a sync asks for the slot: sources already started finish, the sync runs, the build carries on and
    compiles everything; index.md is not rebuilt after every source."""
    import asyncio
    import threading
    import kbos.jobs as jobs
    from kbos.jobs import Job
    from kbos.wiki import compile as wc
    monkeypatch.setattr(jobs, "POLL", 0.05)
    monkeypatch.setattr(wc, "YIELD_CHECK", 0.0)
    for i in range(8):
        services.knowledge.ingest_text(f"Note {i}", f"# Note {i}\n\n" + "Real text about the project. " * 20)
    events, rebuilds = [], []
    sync_started = threading.Event()

    async def fake_compile(svc, doc_id, force=False, provider=None, hint="", refresh_index=True):
        assert refresh_index is False                                # the build refreshes index.md itself
        events.append(("compile", doc_id))
        if len(events) == 2 and not sync_started.is_set():
            sync_started.set()
            def nightly():
                with Job(svc, "Sync"):
                    events.append(("sync", ""))
            threading.Thread(target=nightly).start()
            await asyncio.sleep(0.3)                                 # the sync's note is now there
        await asyncio.sleep(0.01)
        return {"status": "compiled", "pages": [], "usage": {"cost_usd": 0.0}}
    monkeypatch.setattr(wc, "compile_document", fake_compile)
    monkeypatch.setattr(services.wiki, "rebuild_index", lambda: rebuilds.append(1))

    r = asyncio.run(wc.build(services, max_cost=5.0, phases="B", concurrency=2))
    compiled = [d for k, d in events if k == "compile"]
    assert r["compiled"] == 8 and len(set(compiled)) == 8
    sync_at = events.index(("sync", ""))
    assert 2 <= sync_at < len(events) - 1                          # ran mid-build, more sources after it
    assert len(rebuilds) == 1                                      # once at the end, not per source
