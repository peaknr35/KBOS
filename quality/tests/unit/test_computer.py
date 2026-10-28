"""This computer: the read-only profile never reaches private files; access levels decide which tools exist; shell
commands run only when allow-listed, everything else asks, and the deny-list is refused even after approval."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.computer import is_private, profile, scan, suggest
from kbos.computer.actions import allow_listed, denied
from kbos.config import SyncSource
from kbos.services import Services
from tests.conftest import make_settings


@pytest.fixture
def machine(services, tmp_path):
    root = tmp_path / "work"
    (root / "app" / ".git").mkdir(parents=True)
    (root / "app" / "README.md").write_text("# App\nhello", encoding="utf-8")
    (root / ".ssh").mkdir()
    (root / ".ssh" / "id_rsa").write_text("PRIVATE KEY", encoding="utf-8")
    (root / ".env").write_text("TOKEN=abc", encoding="utf-8")
    (root / "node_modules" / "x" / ".git").mkdir(parents=True)
    services.settings.knowledge.sync = [SyncSource(path=str(root))]
    return services, root


def test_profile_maps_the_machine_but_not_private_places(machine):
    svc, root = machine
    p = profile(svc)
    assert p["machine"] and p["drives"] and p["cores"] and p["computer_access"] == "read"
    assert p["git_repos"] == [str(root / "app")]                      # node_modules skipped
    assert not any(".ssh" in x for x in p["git_repos"] + p["synced"])
    assert is_private(root / ".env") and is_private(root / ".ssh" / "id_rsa") and not is_private(root / "app" / "README.md")


def test_scan_saves_one_document_and_one_fact(machine):
    svc, _ = machine
    scan(svc)
    scan(svc)
    docs = svc.db.conn.execute("SELECT COUNT(*) FROM documents WHERE source='computer'").fetchone()[0]
    assert docs == 1
    assert any(m["content"].startswith("Computer ") for m in svc.memory.list())


def test_suggest_skips_what_is_synced(machine):
    svc, root = machine
    assert all(not s["path"].startswith(str(root)) for s in suggest(svc))


def test_access_levels_decide_which_tools_exist(machine):
    svc, _ = machine
    reg = svc.tools
    for t in ("computer_info", "file_list", "file_read"):
        assert reg.check(t, [t])[0]
    ok, why = reg.check("shell_run", ["shell_run"])
    assert not ok and "commands" in why
    svc.settings.computer.access = "commands"
    assert reg.check("shell_run", ["shell_run"])[0] and reg.check("file_write", ["file_write"])[0]
    assert "shell_run" in reg.describe(["shell_run"])


def test_command_rules():
    assert allow_listed("git status") and allow_listed("python --version") and allow_listed("Get-Process")
    for c in ("type .env", "git status; del x", "dir C:\\Users", "cat ../secret", "npm install", "ls .ssh"):
        assert not allow_listed(c), c
    for c in ("format c:", "rm -rf /", "reg delete HKLM\\Software\\x", "shutdown /s /t 0", "runas /user:admin cmd"):
        assert denied(c), c
    assert not denied("git status")


async def test_shell_run_asks_for_anything_not_listed_and_refuses_the_deny_list(machine):
    svc, root = machine
    svc.settings.computer.access = "commands"
    t = svc.tools.tools["shell_run"]
    assert not svc.tools.needs_approval("shell_run", {"command": "git status"})
    assert svc.tools.needs_approval("shell_run", {"command": "pip install requests"})
    out = await t.fn(svc, {"command": "hostname"}, None)
    import platform
    assert platform.node().lower() in out["evidence"][0]["passage"].lower() and out["evidence"][0]["location"] == str(root.resolve())
    refused = await t.fn(svc, {"command": "format c:"}, None)          # even if someone approved it
    assert refused["summary"] == "refused"
    outside = await t.fn(svc, {"command": "dir", "cwd": "C:\\Windows"}, None)
    assert "outside" in outside["content"]


async def test_file_tools_stay_inside_the_synced_folders(machine):
    svc, root = machine
    read = svc.tools.tools["file_read"].fn
    ok = await read(svc, {"path": str(root / "app" / "README.md")}, None)
    assert "hello" in ok["evidence"][0]["passage"]
    for bad in (root / ".env", root / ".ssh" / "id_rsa", root.parent / "elsewhere.txt"):
        assert (await read(svc, {"path": str(bad)}, None))["summary"] == "refused"
    listing = await svc.tools.tools["file_list"].fn(svc, {}, None)
    assert "app" in listing["content"] and ".ssh" not in listing["content"] and ".env" not in listing["content"]


def test_connections_api_is_owner_only(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    c = TestClient(create_app(svc))
    owner = {"Authorization": "Bearer owner-secret"}
    c.post("/api/board/people", json={"name": "Dev"}, headers=owner)
    dev = {"Authorization": "Bearer " + c.post("/api/board/people/Dev/token", headers=owner).json()["token"]}
    assert c.get("/api/connectors", headers=owner).status_code == 200
    for path in ("/api/connectors", "/api/computer", "/api/connectors/import"):
        assert c.get(path, headers=dev).status_code == 401
    assert c.post("/api/computer/access", json={"access": "root"}, headers=owner).status_code == 400
    r = c.post("/api/computer/access", json={"access": "commands"}, headers=owner).json()
    assert r == {"computer_access": "commands", "saved": False}      # a test/demo instance never writes your settings.toml
    assert svc.settings.computer.access == "commands"
