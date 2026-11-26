"""Only the owner's word replaces a kept fact, also over REST: a script, the Obsidian plugin or kbos-memory-js holding the
token is an app (its replacement waits for your yes); the dashboard and an explicit as_owner=true are you."""

import pytest
from fastapi.testclient import TestClient

from kbos.api.app import create_app

TOKEN = "owner-token-for-tests"
OWNER = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def client(services, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", TOKEN)
    return TestClient(create_app(services))


@pytest.fixture
def rome(services):
    return services.memory.remember("I live in Rome").memory_id


def _status(services, mid):
    return services.memory.get(mid)["status"]


def _source(client, mid):
    return next(s for s in client.get(f"/api/memory/{mid}", headers=OWNER).json()["sources"]
                if s["source_type"] not in ("memory", "conflicts_with"))


def test_no_client_header_is_an_app_and_only_proposes(client, services, rome):
    d = client.post("/api/memory", json={"text": "I live in Paris", "kind": "fact"}, headers=OWNER).json()
    assert d["action"] == "propose" and "waiting for your approval" in d["reason"]
    assert _status(services, rome) == "active"
    src = _source(client, d["memory_id"])
    assert (src["source_type"], src["source_id"]) == ("app", "api")
    assert src["label"] == "an app, through the API"


def test_obsidian_is_named_and_only_proposes(client, services, rome):
    d = client.post("/api/memory", json={"text": "I live in Paris"}, headers={**OWNER, "X-KBOS-Client": "obsidian"}).json()
    assert d["action"] == "propose" and _status(services, rome) == "active"
    assert _source(client, d["memory_id"])["label"] == "the Obsidian plugin, through the API"


def test_a_made_up_client_name_is_kept_safe(client, services, rome):
    d = client.post("/api/memory", json={"text": "I live in Paris"},
                    headers={**OWNER, "X-KBOS-Client": "<script>alert(1)</script>"}).json()
    assert _source(client, d["memory_id"])["source_id"] == "api"


def test_owner_token_with_as_owner_replaces(client, services, rome):
    d = client.post("/api/memory", json={"text": "I live in Paris", "as_owner": True}, headers=OWNER).json()
    assert d["action"] == "accept" and d["supersedes"] == rome
    assert _status(services, rome) == "superseded"
    assert _source(client, d["memory_id"])["source_type"] == "user"


def test_another_token_with_as_owner_is_refused(client, services, rome):
    r = client.post("/api/memory", json={"text": "I live in Paris", "as_owner": True},
                    headers={"Authorization": "Bearer kbos_board_someone"})
    assert r.status_code == 401
    assert _status(services, rome) == "active"


def test_a_non_owner_credential_cannot_claim_as_owner(client, services, rome, monkeypatch):
    # any credential that passes the door but is not the owner's own (a future scoped token) gets a clear 403
    monkeypatch.setattr("kbos.api.routes_memory.is_owner", lambda request, settings: False)
    r = client.post("/api/memory", json={"text": "I live in Paris", "as_owner": True}, headers=OWNER)
    assert r.status_code == 403 and "as_owner=true needs the owner" in r.json()["detail"]
    assert _status(services, rome) == "active"
    r = client.post("/api/memory/observe", json={"text": "I live in Paris.", "as_owner": True}, headers=OWNER)
    assert r.status_code == 403


def test_dashboard_is_still_you(client, services, rome):
    dash = {**OWNER, "X-KBOS-Client": "dashboard", "Sec-Fetch-Site": "same-origin"}
    d = client.post("/api/memory", json={"text": "I live in Paris"}, headers=dash).json()
    assert d["action"] == "accept" and d["supersedes"] == rome
    src = _source(client, d["memory_id"])
    assert (src["source_type"], src["source_id"]) == ("user", "explicit")


def test_copying_the_dashboard_header_from_a_script_does_not_make_you(client, services, rome):
    d = client.post("/api/memory", json={"text": "I live in Paris"}, headers={**OWNER, "X-KBOS-Client": "dashboard"}).json()
    assert d["action"] == "propose" and _status(services, rome) == "active"
    cross = {**OWNER, "X-KBOS-Client": "dashboard", "Sec-Fetch-Site": "cross-site"}
    assert client.post("/api/memory", json={"text": "I live in Oslo"}, headers=cross).json()["action"] == "propose"


def test_observe_from_an_app_is_not_you(client, services, rome):
    out = client.post("/api/memory/observe", json={"text": "I live in Paris now."},
                      headers={**OWNER, "X-KBOS-Client": "my-script"}).json()
    assert out and all(d["action"] != "accept" for d in out)
    assert _status(services, rome) == "active"
    assert _source(client, out[0]["memory_id"])["label"] == "an app (my-script), through the API"
