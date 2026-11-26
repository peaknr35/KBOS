"""Outside installs: doctor as JSON for agents, registrations that point nowhere, oversized bodies, the tailnet door on
/mcp, and an old database upgraded to the latest schema."""

import json

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.cli import doctor
from kbos.services import Services
from kbos.storage import db as dbmod
from kbos.storage.db import _statements, connect, migrate
from tests.conftest import make_settings

HOST = "my-pc.tail1234.ts.net"


def test_doctor_json_lists_every_check_with_its_fix():
    r = doctor.Report(quiet=True)
    r.add(doctor.OK, "python", "3.11")
    r.add(doctor.FAIL, "schema", "behind", "kbos up --restart")
    out = r.as_json()
    assert out["ok"] is False and out["exit_code"] == 1 and out["counts"] == {"ok": 1, "warn": 0, "fail": 1}
    assert out["checks"][1] == {"name": "schema", "level": "fail", "detail": "behind", "fix": "kbos up --restart"}
    json.dumps(out)


def test_a_registration_pointing_at_a_missing_command_fails(tmp_path, monkeypatch):
    cfg = tmp_path / ".claude.json"
    cfg.write_text(json.dumps({"mcpServers": {"kbos": {"command": str(tmp_path / "gone" / "kbos.exe"), "args": ["mcp"]}},
                               "projects": {"x": {"mcpServers": {"other": {"command": "node"}}}}}), encoding="utf-8")
    monkeypatch.setattr(doctor, "_client_configs", lambda: [("Claude Code", cfg)])
    r = doctor.Report(quiet=True)
    doctor._registrations(r, None)
    assert r.rows[0][0] == doctor.FAIL and "gone" in r.rows[0][2]
    cfg.write_text(json.dumps({"mcpServers": {"kbos": {"type": "http", "url": "http://127.0.0.1:8787/mcp"}}}), encoding="utf-8")
    r = doctor.Report(quiet=True)
    doctor._registrations(r, None)
    assert r.rows[0][0] == doctor.OK


def test_oversized_json_bodies_are_refused(tmp_path):
    c = TestClient(create_app(Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")))
    big = "x" * (9 * 1024 * 1024)
    resp = c.post("/api/notes", content=json.dumps({"title": "t", "text": big}), headers={"content-type": "application/json"})
    assert resp.status_code == 413


def test_mcp_on_the_tailnet_door_needs_the_owner_login(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)              # no token: before, /mcp let the tailnet in
    s = make_settings(tmp_path, remote={"trust_tailnet": True, "tailnet_host": HOST, "owner_login": "owner@example.com",
                                        "port": 80})
    c = TestClient(create_app(Services(s, db_path=tmp_path / "k.sqlite")))
    resp = c.post("/mcp", headers={"host": HOST, "tailscale-user-login": "someone@else.com"}, json={})
    assert resp.status_code == 401


def test_an_old_database_upgrades_to_the_latest_with_its_data(tmp_path):
    path = tmp_path / "old.sqlite"
    files = dbmod._migration_files()
    old = [f for f in files if f.name <= "0020"]
    conn = connect(path)
    conn.execute("CREATE TABLE schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    for f in old:                                              # a database last opened by an October build
        for stmt in _statements(f.read_text(encoding="utf-8")):
            conn.execute(stmt)
        conn.execute("INSERT INTO schema_migrations VALUES (?, '2026-10-01')", (f.name,))
    conn.execute("INSERT INTO memories (id, kind, content, norm, status, scope, created_at, updated_at) "
                 "VALUES ('mem_old', 'fact', 'kept through the upgrade', 'kept through the upgrade', 'active', 'global', "
                 "'2026-10-01', '2026-10-01')")
    applied = migrate(conn)
    assert applied == [f.name for f in files if f.name > "0020"]
    assert conn.execute("SELECT content FROM memories WHERE id='mem_old'").fetchone()[0] == "kept through the upgrade"
    assert migrate(conn) == []
