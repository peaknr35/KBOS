"""This phone (M63): the access level decides what the iPhone's Shortcuts may send, synced notes become searchable
documents updated in place, and suggested reminders come only at "act" and only once."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from kbos import phone
from kbos.api.app import create_app


@pytest.fixture
def client(services):
    return TestClient(create_app(services))


def test_levels_gate_what_comes_in(services, client):
    services.settings.phone.access = "off"
    assert client.post("/api/phone/capture", json={"text": "Idea: a loyalty card for Harbor customers"}).status_code == 403
    services.settings.phone.access = "capture"
    assert client.post("/api/phone/capture", json={"text": "Idea: a loyalty card for Harbor customers"}).status_code == 200
    r = client.post("/api/phone/sync", json={"notes": [{"title": "Plans", "body": "x"}]})
    assert r.status_code == 403 and "sync" in r.json()["detail"]
    assert client.get("/api/phone/outbox").status_code == 403


def test_synced_notes_are_searchable_and_update_in_place(services, client):
    services.settings.phone.access = "sync"
    note = {"title": "Harbor ideas", "body": "Offer a weekend callout bundle.", "created": "2026-10-01", "modified": "2026-10-02"}
    r = client.post("/api/phone/sync", json={"notes": [note], "folder": "KBOS",
                                              "reminders": [{"title": "Call Northwind", "due": "2026-11-03"}],
                                              "events": [{"title": "Harbor review", "start": "2026-11-02 10:00"}]}).json()
    assert r == {"notes": 1, "reminders": 1, "events": 1}
    client.post("/api/phone/sync", json={"notes": [{**note, "body": "Offer a weekend callout bundle and a loyalty card."}]})
    docs = services.db.conn.execute("SELECT title, project FROM documents WHERE source='phone' ORDER BY title").fetchall()
    assert [d[0] for d in docs] == ["Harbor ideas", "iPhone calendar: next 7 days", "iPhone reminders: Reminders"]
    assert all(d[1] == "iPhone" for d in docs)
    assert any("loyalty" in h.text for h in services.knowledge.search("weekend callout bundle"))
    st = client.get("/api/phone").json()
    assert st["access"] == "sync" and st["documents"] == 3 and st["last"]["notes"]["items"] == 1


def test_act_suggests_each_due_promise_once(services, client):
    services.settings.phone.access = "act"
    d = services.memory.remember(f"I will send the Acme report by {(date.today() + timedelta(days=2)).isoformat()}", kind="commitment")
    services.db.conn.execute("UPDATE memories SET due_on=? WHERE id=?", ((date.today() + timedelta(days=2)).isoformat(), d.memory_id))
    items = client.get("/api/phone/outbox").json()
    assert len(items) == 1 and "Acme report" in items[0]["title"]
    assert client.post(f"/api/phone/outbox/{items[0]['id']}", json={"status": "added"}).json() == {"ok": True}
    assert client.get("/api/phone/outbox").json() == []            # added once, never suggested again


def test_access_level_is_saved_and_listed(services, client):
    assert client.post("/api/phone/access", json={"access": "sync"}).json()["access"] == "sync"
    assert services.settings.phone.access == "sync"
    assert client.post("/api/phone/access", json={"access": "everything"}).status_code == 422
    assert phone.LEVELS == ("off", "capture", "sync", "act")
