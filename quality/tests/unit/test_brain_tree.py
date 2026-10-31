"""A brain of brains (M40): events know their brain, every folder is a brain with the same numbers as the big one
(limited to what is its own), a parent hears its children, and the root's numbers don't change."""

from __future__ import annotations

from kbos.brains import scope as S
from kbos.brains import tree
from kbos.brains.stats import brain_stats


def _docs(services):
    k = services.knowledge
    k.ingest_text("Plan", "# Plan\n\nThe launch plan.", location="E:/Work/Acme/notes/plan.md", project="Acme")
    k.ingest_text("API", "# API\n\nThe API design.", location="E:/Work/Acme/app/api/design.md", project="Acme")
    k.ingest_text("UI", "# UI\n\nThe screens.", location="E:/Work/Acme/app/web/screens.md", project="Acme")
    k.ingest_text("Recipes", "# Soup\n\nAdd salt.", location="E:/Home/Cooking/soup.md", project="Cooking")
    tree.invalidate()


def test_ids_parents_and_breadcrumbs():
    assert S.valid("project:Acme/app/web") and S.valid("all") and not S.valid("project:../x") and not S.valid("nope")
    assert S.parent("project:Acme/app/web") == "project:Acme/app" and S.parent("project:Acme") == "all"
    assert [b["label"] for b in tree.breadcrumbs("project:Acme/app/web")] == ["All brains", "Acme", "app", "web"]


def test_the_tree_follows_the_folders(services):
    _docs(services)
    root = tree.node(services.db.conn, "all")
    assert {c["id"]: c["total"] for c in root["children"]} == {"project:Acme": 3, "project:Cooking": 1}
    acme = tree.node(services.db.conn, "project:Acme")
    assert {c["label"]: c["total"] for c in acme["children"]} == {"app": 2, "notes": 1} and acme["total"] == 3
    app = tree.node(services.db.conn, "project:Acme/app")
    assert {c["label"] for c in app["children"]} == {"api", "web"}
    web = tree.node(services.db.conn, "project:Acme/app/web")
    assert web["children"] == [] and web["items_here"] == 1


def test_events_know_their_brain(services):
    _docs(services)
    conn = services.db.conn
    doc = conn.execute("SELECT id FROM documents WHERE title='UI'").fetchone()[0]
    assert S.doc_scope(conn, doc) == "project:Acme/app/web"
    services.events.emit("_system", "tool", "edited screens", data={"document_id": doc})
    services.events.emit("_system", "tool", "elsewhere", data={"scope": "project:Cooking"})
    rows = dict(conn.execute("SELECT message, scope FROM events WHERE type='tool'").fetchall())
    assert rows == {"edited screens": "project:Acme/app/web", "elsewhere": "project:Cooking"}


def test_a_folder_brain_has_the_same_numbers_limited_to_its_own(services):
    _docs(services)
    conn = services.db.conn
    doc = conn.execute("SELECT id FROM documents WHERE title='API'").fetchone()[0]
    services.events.emit("_system", "tool", "read the api", data={"document_id": doc})
    whole = brain_stats(services, "all")
    acme, app, web = (brain_stats(services, b) for b in ("project:Acme", "project:Acme/app", "project:Acme/app/web"))
    assert set(acme) >= {k for k in whole if k not in ("modulators", "last_sleep", "release", "claims_approved", "claims_review",
                                                       "synapses", "strong_synapses", "lessons", "open_threads", "memory_kinds")}
    assert (acme["documents"], app["documents"], web["documents"]) == (3, 2, 1)
    assert app["tool_calls"] == 1 and acme["tool_calls"] == 1 and web["tool_calls"] == 0     # a parent hears its child
    assert brain_stats(services, "project:Cooking")["documents"] == 1
    assert whole["documents"] == 4 and whole["brain"] == "all"                                # the root is unchanged


def test_the_stream_filter_and_scoped_items(services):
    _docs(services)
    from kbos.api.routes_brain import scoped_items
    lists = scoped_items(services.db.conn, "project:Acme/app")
    kind, q, params = lists["temporal"][0]
    ids = [r[0] for r in services.db.conn.execute(q, params)]
    titles = {services.db.conn.execute("SELECT title FROM documents WHERE id=?", (i,)).fetchone()[0] for i in ids}
    assert titles == {"API", "UI"}
