"""M66: a scoped or one-off exception qualifies a global preference instead of replacing or contradicting it; claims
keep their exceptions; standing questions are refreshed by sleep and approved by you; purge leaves no trace."""

from __future__ import annotations

import json

from kbos.memory.semantic import claims, standing


def _local_first(m):
    m.remember("Our apps run on local-first hosting without a cloud server", kind="fact")
    m.remember("Local-first hosting keeps our apps running without a cloud server", kind="fact")


def test_named_exception_is_scoped_and_never_a_rival(services):
    m = services.memory
    g = m.remember("I prefer local-first hosting for my apps", kind="preference")
    e = m.remember("For the Harbor project I prefer cloud hosting for my apps", kind="preference")
    assert e.action == "accept" and m.get(e.memory_id)["scope"] == "project:Harbor"
    assert m.get(g.memory_id)["status"] == "active"                       # not superseded, not a conflict
    assert "local-first" in m.recall("what hosting do I prefer for my apps").text
    assert "cloud" not in m.recall("what hosting do I prefer for my apps").text
    assert "cloud" in m.recall("what hosting do I prefer for my apps", scope="project:Harbor").text


def test_scope_matches_an_existing_spelling(services):
    m = services.memory
    m.remember("Deploys happen on Fridays", kind="fact", scope="project:Harbor")
    e = m.remember("For the HARBOR project I prefer short standups", kind="preference")
    assert m.get(e.memory_id)["scope"] == "project:Harbor"


def test_one_off_exception_is_a_note_without_a_slot(services):
    m = services.memory
    g = m.remember("I prefer local-first hosting for my apps", kind="preference")
    e = m.remember("Just this once use cloud hosting for my apps", kind="preference")
    got = m.get(e.memory_id)
    assert got["subject"] == "exception" and not got.get("predicate")
    assert m.get(g.memory_id)["status"] == "active"


def test_from_now_on_still_replaces_the_global_value(services):
    m = services.memory
    g = m.remember("My manager is Dana", kind="fact")
    m.remember("From now on my manager is Lee", kind="fact")
    assert m.get(g.memory_id)["status"] != "active"


def test_claim_keeps_its_exceptions_and_purge_strips_them(services):
    m = services.memory
    _local_first(m)
    one = m.remember("Just this once our apps run on a cloud server for the demo", kind="fact")
    scoped = m.remember("For the Harbor project our apps run on a cloud server", kind="fact")
    stats = m.build_claims(publish=True)
    assert stats["contradictions"] == 0
    [c] = [c for c in claims.list_claims(services.db.conn) if "local-first" in c["statement"].lower()]
    assert len(c["sources"]) == 2
    assert {e["source_id"] for e in c["exceptions"]} == {one.memory_id, scoped.memory_id}
    assert all(e["source_id"] for e in claims.active_release(services.db.conn)["manifest"][0]["exceptions"])
    assert "exception (project:Harbor)" in m.recall("where do our apps run hosting").text
    m.forget(scoped.memory_id, purge=True)
    [c] = [x for x in claims.list_claims(services.db.conn) if x["id"] == c["id"]]
    assert scoped.memory_id not in json.dumps(c["exceptions"])
    for _v, manifest in services.db.conn.execute("SELECT version, manifest FROM releases").fetchall():
        assert scoped.memory_id not in manifest


def test_standing_answer_waits_for_approval(services):
    m, conn = services.memory, services.db.conn
    g = m.remember("I prefer local-first hosting for the Harbor app", kind="preference", scope="project:Harbor")
    q = standing.add(conn, "project:Harbor", "What hosting do I prefer for the Harbor app?")
    [p] = standing.check(services)
    assert p["status"] == "proposed" and g.memory_id in p["proposed_sources"] and p["answer"] == ""
    q = standing.approve(conn, q["id"])
    assert q["status"] == "current" and "local-first" in q["answer"] and q["sources"]
    assert standing.check(services) == []                                  # nothing changed, nothing proposed
    m.remember("For the Harbor app I also prefer hosting with nightly backups", kind="preference", scope="project:Harbor")
    [p] = standing.check(services)
    assert p["proposed_answer"] and p["answer"] == q["answer"]             # approved answer unchanged until you approve
    assert standing.approved(conn, "project:Harbor")[0]["answer"] == q["answer"]
    assert standing.approved(conn, "project:Globex") == []
    m.forget(g.memory_id, purge=True)
    q = standing.get(conn, q["id"])
    assert "local-first" not in q["answer"] + q["proposed_answer"] and g.memory_id not in q["sources"]


def test_standing_rejects_bad_scope(services):
    import pytest
    with pytest.raises(ValueError):
        standing.add(services.db.conn, "team:x", "what?")


def test_standing_api(services, monkeypatch):
    from fastapi.testclient import TestClient
    from kbos.api.app import create_app
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    services.memory.remember("I prefer local-first hosting for the Harbor app", kind="preference", scope="project:Harbor")
    c = TestClient(create_app(services))
    assert c.post("/api/standing", json={"question": "hosting?", "scope": "team:x"}).status_code == 400
    q = c.post("/api/standing", json={"question": "What hosting do I prefer for the Harbor app?", "scope": "project:Harbor"}).json()
    assert c.post(f"/api/standing/{q['id']}/approve").status_code == 400        # nothing proposed yet
    assert c.post(f"/api/standing/{q['id']}/refresh").json()["status"] == "proposed"
    assert "local-first" in c.post(f"/api/standing/{q['id']}/approve").json()["answer"]
    assert c.get("/api/standing", params={"scope": "project:Harbor"}).json()[0]["status"] == "current"
    assert c.post("/api/standing/nope/refresh").status_code == 404
