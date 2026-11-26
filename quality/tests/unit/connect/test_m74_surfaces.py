"""M74 part D: what the API, MCP tools and CLI say back. AI-added rules and decisions name the tool and wait for the
owner; bad input and unknown ids give a clear one-line answer (exit 1 / HTTP 4xx), never a traceback or false success."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from kbos.api.app import create_app
from kbos.mcp import build_server


def _text(result) -> str:
    return "\n".join(c.text for c in result.content if getattr(c, "text", None))


# ---------------- MCP ----------------

async def test_mcp_lesson_is_proposed_and_names_the_tool_then_owner_approves(services, monkeypatch, capsys):  # S3-1
    async with Client(build_server(services)) as c:
        r = await c.call_tool("lesson_add", {"text": "Always cite the source document by name", "scope": "all"})
    row = services.db.conn.execute("SELECT id, status, source FROM lessons").fetchone()
    assert (row["status"], row["source"][:4]) == ("proposed", "mcp:"), dict(row)
    assert "kbos lesson approve" in _text(r)
    from kbos.cli import main as M
    monkeypatch.setattr(M, "_svc", lambda: services)
    M.main(["lesson", "approve", row["id"]])                    # the owner's word makes it active
    assert services.db.conn.execute("SELECT status FROM lessons WHERE id=?", (row["id"],)).fetchone()[0] == "active"


def test_owner_lesson_from_cli_stays_active(services, monkeypatch, capsys):     # S3-1, unchanged path
    from kbos.cli import main as M
    monkeypatch.setattr(M, "_svc", lambda: services)
    M.main(["lesson", "add", "Keep", "answers", "short"])
    row = services.db.conn.execute("SELECT status, source FROM lessons").fetchone()
    assert (row["status"], row["source"]) == ("active", "you")


async def test_mcp_decide_names_the_tool(services):                                 # S3-2
    async with Client(build_server(services)) as c:
        await c.call_tool("decide", {"title": "Use SQLite for the ledger", "conclusion": "yes"})
    d = services.db.conn.execute("SELECT decided_by, status FROM decisions").fetchone()
    assert d["decided_by"].startswith("mcp:") and d["status"] == "decided", dict(d)


async def test_mcp_decide_outcome_needs_no_title(services):                         # S3-3
    did = services.decisions.record("Ship on Friday", "ship")["id"]
    async with Client(build_server(services)) as c:
        r = await c.call_tool("decide", {"decision_id": did, "outcome": "it went fine"})
        empty = await c.call_tool("decide", {})
    assert not r.is_error and "it went fine" in _text(r)
    assert not empty.is_error and "title" in _text(empty).lower()
    assert services.db.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 1


async def test_mcp_decide_bad_review_is_a_clear_message(services):                 # S3-4
    async with Client(build_server(services)) as c:
        r = await c.call_tool("decide", {"title": "Pick a host", "review": "garbage"})
    assert not r.is_error and "review" in _text(r).lower(), _text(r)
    assert services.db.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0


async def test_mcp_unknown_add_bad_due_writes_nothing(services):                    # S3-8
    async with Client(build_server(services)) as c:
        r = await c.call_tool("unknown_add", {"question": "Will customers pay monthly?", "decision": "Pricing model",
                                               "due": "garbage"})
    assert "due" in _text(r)
    assert services.db.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0


# ---------------- API ----------------

def _client(services):
    return TestClient(create_app(services))


def test_non_ascii_bearer_token_is_401_not_500(services, monkeypatch):            # S3-5
    monkeypatch.setenv("KBOS_API_TOKEN", "test-token-not-real")
    c = _client(services)
    bad = {"Authorization": "Bearer tökén".encode()}
    assert c.get("/api/memory", headers=bad).status_code == 401
    assert c.post("/mcp", headers=bad, json={}).status_code == 401
    assert c.get("/api/memory", headers={"Authorization": "Bearer test-token-not-real"}).status_code == 200


def test_api_unknown_memory_ids_are_404(services):                                 # S3-7
    c = _client(services)
    for path in ("/api/memory/nope/approve", "/api/memory/nope/pin", "/api/memory/nope/close"):
        assert c.post(path).status_code == 404, path
    assert c.delete("/api/memory/nope").status_code == 404
    assert c.post("/api/memory/resolve", json={"keep": "a", "drop": "b"}).status_code == 404
    assert c.post("/api/memory-trust/nope", json={"trust": "high"}).status_code == 404


# ---------------- CLI ----------------

@pytest.fixture
def cli(services, monkeypatch, tmp_path):
    from kbos.cli import main as M
    monkeypatch.setattr(M, "_svc", lambda: services)
    monkeypatch.setattr("kbos.config.get_settings", lambda: services.settings)   # LEAD-REPAIRED: commands that read the global settings (kbos graph) stay on scratch data too
    monkeypatch.chdir(tmp_path)

    def run(*args) -> str:
        with pytest.raises(SystemExit) as e:
            M.main(list(args))
        msg = e.value.code
        assert isinstance(msg, str) and msg.startswith("kbos: ") and "\n" not in msg, (args, msg)
        return msg
    return run


@pytest.mark.parametrize("args", [
    ("decide", "outcome", "nope", "x"), ("correct", "nope", "x"), ("timer", "came-back", "nope"),
    ("release", "activate", "99"), ("release", "rollback"), ("vocab", "import", "nofile.csv"),
    ("answer", "nope", "approve"), ("revise", "nope", "fix"), ("council", "ask", "nope", "q"),
    ("agents", "star", "nope"), ("retry", "nope"), ("graph", "explain", "nope", "x"), ("ingest", "Z:/nope/missing"),
])
def test_cli_missing_id_or_file_is_one_line(cli, args):                            # S3-6
    cli(*args)


@pytest.mark.parametrize("args", [
    ("memory", "approve", "nope"), ("memory", "resolve", "a", "b"), ("forget", "nope"), ("cancel", "nope"),
    ("claims", "approve", "nope"),
])
def test_cli_unknown_id_is_not_success(cli, args):                                 # S3-7
    assert args[-1] in cli(*args)                                                    # names the id it could not find


def test_cli_decide_bad_review(cli, services):                                     # S3-4
    assert "review" in cli("decide", "add", "Pick a host", "--review", "garbage")
    assert services.db.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 0


# ---------------- store errors (M74 part C) surface as 4xx / one line ----------------

def _mem_id(services) -> str:
    return services.memory.remember("The office is in Leeds", kind="fact").memory_id


def _raise(exc):
    def f(*a, **k):
        raise exc
    return f


def test_api_correct_and_resolve_map_store_errors(services, monkeypatch):
    from kbos.memory.semantic.store import Decision
    mid, c = _mem_id(services), _client(services)
    seen = {}

    def correct(memory_id, new_text, source=("user", "correction")):
        seen["source"] = source
        raise ValueError("it was forgotten: nothing to correct")
    monkeypatch.setattr(services.memory, "correct", correct)
    r = c.post(f"/api/memory/{mid}/correct", json={"text": "Manchester"})
    assert r.status_code == 400 and "forgotten" in r.json()["detail"]
    assert seen["source"][0] == "app"                       # a script with the token is not the owner speaking
    monkeypatch.setattr(services.memory, "resolve_conflict", _raise(ValueError("keep and drop are the same memory")))
    assert c.post("/api/memory/resolve", json={"keep": mid, "drop": mid}).status_code == 400
    monkeypatch.setattr(services.memory, "resolve_conflict", _raise(KeyError("gone")))
    assert c.post("/api/memory/resolve", json={"keep": mid, "drop": mid}).status_code == 404
    monkeypatch.setattr(services.memory, "correct", lambda *a, **k: Decision("reject", reason="refused"))
    assert c.post(f"/api/memory/{mid}/correct", json={"text": "x"}).json()["action"] == "reject"


def test_cli_correct_refusal_and_resolve_errors_are_one_line(cli, services, monkeypatch):
    from kbos.memory.semantic.store import Decision
    mid = _mem_id(services)
    monkeypatch.setattr(services.memory, "correct", lambda *a, **k: Decision("reject", reason="asks to reveal a secret"))
    assert "asks to reveal a secret" in cli("correct", mid, "x")
    monkeypatch.setattr(services.memory, "correct", _raise(ValueError("it was rejected")))
    assert "it was rejected" in cli("correct", mid, "x")
    monkeypatch.setattr(services.memory, "resolve_conflict", _raise(ValueError("same memory")))
    assert "same memory" in cli("memory", "resolve", mid, mid)
