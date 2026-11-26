"""The doors docs/operations/security-audit-2026-11.md found open, kept closed."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from kbos.api.auth import startup_check
from kbos.api.ratelimit import Limiter, caller_key
from kbos.providers.base import ChatRequest, ProviderError
from kbos.services import Services
from kbos.storage import restore_test


# ---- door 7: WhatsApp answers only listed numbers; an empty list answers nobody ----
async def test_whatsapp_empty_allow_list_answers_nobody(services, monkeypatch):
    from kbos.integrations import whatsapp
    sent = []

    async def fake_send(svc, to, text):
        sent.append(text)
    monkeypatch.setattr(whatsapp, "send_text", fake_send)
    services.settings.integrations.whatsapp_allowed_numbers = []
    assert await whatsapp.handle_message(services, {"id": "wa-1", "from": "15550001111", "text": "/board"}) is None
    services.settings.integrations.whatsapp_allowed_numbers = ["15550002222"]
    assert await whatsapp.handle_message(services, {"id": "wa-2", "from": "15550001111", "text": "/board"}) is None
    assert sent == []
    await whatsapp.handle_message(services, {"id": "wa-3", "from": "15550002222", "text": "/board"})
    assert sent                                            # the listed number still gets its answer


# ---- door 6: a made-up token per request doesn't buy a fresh rate-limit bucket ----
def _req(settings, auth: str | None, ip: str = "203.0.113.7"):
    return SimpleNamespace(headers={"authorization": auth} if auth else {}, client=SimpleNamespace(host=ip),
                           app=SimpleNamespace(state=SimpleNamespace(services=SimpleNamespace(settings=settings))))


def test_rotating_fake_tokens_share_one_ip_bucket(settings, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-token-for-tests")
    keys = {caller_key(_req(settings, f"Bearer guess-{n}")) for n in range(50)}
    assert keys == {"ip:203.0.113.7"}
    assert caller_key(_req(settings, "Bearer owner-token-for-tests")).startswith("t:")
    lim = Limiter(per_min=5, heavy_per_min=0)
    waits = [lim.check(caller_key(_req(settings, f"Bearer guess-{n}")), "/api/memory", "GET") for n in range(8)]
    assert waits[:5] == [0.0] * 5 and all(w > 0 for w in waits[5:])


def test_model_backed_routes_count_as_heavy():
    lim = Limiter(per_min=1000, heavy_per_min=1)
    for path in ("/api/voice/turn", "/api/contextlab/runs", "/api/brains/think", "/api/nudges/run"):
        assert lim.check("ip:x" + path, path, "POST") == 0.0
        assert lim.check("ip:x" + path, path, "POST") > 0


# ---- door 5: `kbos serve --host 0.0.0.0` with no token refuses to start, like [server] host = "0.0.0.0" ----
def test_serve_host_flag_reaches_the_startup_check(tmp_path, monkeypatch):
    import uvicorn

    from kbos.cli.main import cmd_serve
    from kbos.config import get_settings
    toml = tmp_path / "settings.toml"
    toml.write_text(f'[server]\nhost = "127.0.0.1"\n[paths]\ndata_dir = "{(tmp_path / "data").as_posix()}"\n', encoding="utf-8")
    monkeypatch.setenv("KBOS_SETTINGS", str(toml))
    monkeypatch.setenv("KBOS_SERVER__HOST", "127.0.0.1")       # restored after the test (cmd_serve overwrites it)
    ran = {}
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: ran.update(k))
    get_settings.cache_clear()
    try:
        startup_check(get_settings())                           # 127.0.0.1 with no token: fine
        cmd_serve(SimpleNamespace(host="0.0.0.0", port=None, reload=False))
        assert ran["host"] == "0.0.0.0" and ran["access_log"] is False
        assert get_settings().server.host == "0.0.0.0"
        with pytest.raises(RuntimeError, match="KBOS_API_TOKEN"):
            startup_check(get_settings())
    finally:
        get_settings.cache_clear()


# ---- door 6: past [budget] hard_daily_usd no paid call goes out, from any path ----
def _spend(services, usd: float) -> None:
    from kbos.budget import forget_cache
    from kbos.storage import now
    services.db.conn.execute("INSERT INTO events (run_id, type, data, created_at) VALUES (?,?,?,?)",
                             ("usage", "usage", json.dumps({"cost_usd": usd}), now()))
    forget_cache()


def test_hard_cap_stops_every_paid_call(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-tests")
    settings.budget.hard_daily_usd = 0.5
    svc = Services(settings, db_path=tmp_path / "kbos.sqlite")
    _spend(svc, 0.75)
    req = ChatRequest(messages=[{"role": "user", "content": "hi"}])
    with pytest.raises(ProviderError) as e:
        asyncio.run(svc.provider("openai").complete(req))
    assert e.value.status == 402 and "hard daily cap" in str(e.value)

    async def drain():
        return [c async for c in svc.provider("openai").stream(req)]
    with pytest.raises(ProviderError, match="hard daily cap"):
        asyncio.run(drain())
    assert asyncio.run(svc.provider("stub").complete(req)).text           # local models keep working
    assert svc.provider("openai", byok_key="their-own-key").spend_gate is None   # a caller's own key isn't your budget


def test_no_hard_cap_no_gate_effect(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key-for-tests")
    svc = Services(settings, db_path=tmp_path / "kbos.sqlite")
    _spend(svc, 100.0)
    assert svc.provider("openai").spend_gate() is None                    # hard_daily_usd = 0 = off


# ---- recovery: a restore that was actually tested, and timed ----
def test_restore_test_copies_opens_and_checks(services, settings):
    services.db.conn.execute("INSERT INTO events (run_id, type, data, created_at) VALUES ('r', 'status', '{}', '2026-11-01')")
    r = restore_test.run(services._db_path, settings.data_dir)
    assert r["ok"], r["problems"]
    assert r["tables"] > 10 and r["seconds"] >= 0 and "copy_seconds" in r
    assert not list((settings.data_dir / "backups").glob("restore-test-*.sqlite"))   # the copy is cleaned up
    assert restore_test.last(settings.data_dir)["ok"] is True
    kept = restore_test.run(services._db_path, settings.data_dir, keep=True)
    assert kept["ok"] and kept["newest_backup_hours"] is not None


def test_restore_test_fails_loudly_on_a_broken_file(settings, tmp_path):
    bad = tmp_path / "broken.sqlite"
    bad.write_bytes(b"this is not a database" * 100)
    r = restore_test.run(bad, settings.data_dir)
    assert r["ok"] is False and r["problems"]
    assert restore_test.run(tmp_path / "missing.sqlite", settings.data_dir)["ok"] is False


def test_doctor_flags_the_audit_doors(settings):
    from kbos.cli.doctor import Report, _audit_2026_11
    settings.integrations.whatsapp_enabled = True
    settings.integrations.whatsapp_allowed_numbers = []
    r = Report(quiet=True)
    _audit_2026_11(r, settings)
    names = {name: level for level, name, _, _ in r.rows}
    assert names["security: hard spend cap"] == "warn"
    assert names["security: whatsapp"] == "warn"
    assert names["restore tested"] == "warn"


def test_an_unfinished_copy_is_not_counted_as_a_backup(settings):
    backups = settings.data_dir / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stopped = backups / "pre-migrate-20261103-201208.sqlite"
    stopped.write_bytes(b"\0" * 8192)                      # what a start stopped mid-copy left behind
    (backups / "pre-migrate-20261103-201208.sqlite-journal").write_bytes(b"\0" * 1024)
    good, broken = restore_test.copies(settings.data_dir)
    assert good == [] and broken == [stopped]
    assert restore_test.newest_backup_hours(settings.data_dir) is None


def test_pre_migrate_copy_appears_only_when_whole(tmp_path):
    import sqlite3

    from kbos.storage.db import copy_before_migrate
    db = tmp_path / "kbos.sqlite"
    sqlite3.connect(db).execute("CREATE TABLE t (x)").connection.commit()    # no migrations applied = all pending
    backups = tmp_path / "data" / "backups"
    backups.mkdir(parents=True)
    (backups / "pre-migrate-20261101-000000.sqlite.partial").write_bytes(b"\0" * 100)   # an earlier stopped start
    dest = copy_before_migrate(db, tmp_path / "data")
    assert dest and dest.name.endswith(".sqlite") and restore_test.whole(dest)
    assert not list(backups.glob("*.partial*"))
