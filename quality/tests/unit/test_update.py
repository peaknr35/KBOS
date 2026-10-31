"""M26: `kbos update` — versions and the changelog, back up first, never touch the preserve set, roll back."""

from __future__ import annotations

import sqlite3
import zipfile
from types import SimpleNamespace

import pytest

from kbos.cli import update
from tests.conftest import make_settings

LOG = """# What's new

## 2026.11.02 — Newer
- second

## 2026.10.29 — Teams
- first

## 2026.10.28
- older
"""


def _install(root, version="2026.10.29", app="old"):
    (root / "app" / "src").mkdir(parents=True, exist_ok=True)
    (root / "VERSION").write_text(version + "\n", encoding="utf-8")
    (root / "app" / "src" / "core.py").write_text(app, encoding="utf-8")
    (root / ".env").write_text("SECRET=mine\n", encoding="utf-8")
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / "notes.md").write_text("my notes", encoding="utf-8")
    (root / "factory" / "config").mkdir(parents=True, exist_ok=True)
    (root / "factory" / "config" / "settings.toml").write_text("mine = true\n", encoding="utf-8")


def _release(root):
    _install(root, version="2026.11.02", app="new")
    (root / ".env").write_text("SECRET=theirs\n", encoding="utf-8")
    (root / "data" / "notes.md").write_text("their notes", encoding="utf-8")
    (root / "factory" / "config" / "settings.toml").write_text("theirs = true\n", encoding="utf-8")
    (root / "app" / "src" / "added.py").write_text("x = 1\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text(LOG, encoding="utf-8")


def test_changelog_and_versions():
    assert update.vkey("2026.11.02") > update.vkey("2026.10.29") > update.vkey("2026.9.30")
    got = update.changelog(LOG, after="2026.10.28", upto="2026.11.02")
    assert [(e["version"], e["title"]) for e in got] == [("2026.11.02", "Newer"), ("2026.10.29", "Teams")]
    assert update.changelog(LOG, upto="2026.10.29")[0]["version"] == "2026.10.29"
    for p in ("data/x.sqlite", ".env", "factory/config/settings.toml", "references-private/a", "KB OS/n.md", ".venv/x"):
        assert update.preserved(p)
    assert not update.preserved("app/src/kbos/x.py") and not update.preserved(".env.example")


def test_folder_update_keeps_your_data_and_rolls_back(tmp_path):
    root, new = tmp_path / "kbos", tmp_path / "kbos-new"
    _install(root)
    _release(new)
    s = make_settings(tmp_path, paths={"data_dir": str(root / "data")})
    info = update.check(root, str(new))
    assert info["update_available"] and info["latest"] == "2026.11.02" and info["notes"][0]["title"] == "Newer"
    files = update._incoming(root, info["source"])
    assert "app/src/core.py" in files and ".env" not in files and "data/notes.md" not in files
    assert "factory/config/settings.toml" not in files
    m = update.backup(root, s, info["source"], files, stamp="t1")
    assert (root / "data" / "updates" / "t1" / "code" / "app" / "src" / "core.py").read_text() == "old"
    assert m["new_files"] == ["CHANGELOG.md", "app/src/added.py"] or "app/src/added.py" in m["new_files"]
    update.apply(root, info["source"], files)
    assert update.read_version(root) == "2026.11.02" and (root / "app" / "src" / "core.py").read_text() == "new"
    assert (root / ".env").read_text() == "SECRET=mine\n"                       # the preserve set is untouched
    assert (root / "data" / "notes.md").read_text() == "my notes"
    assert (root / "factory" / "config" / "settings.toml").read_text() == "mine = true\n"
    r = update.rollback(root, s)
    assert r["to_version"] == "2026.10.29" and (root / "app" / "src" / "core.py").read_text() == "old"
    assert not (root / "app" / "src" / "added.py").exists()


def test_zip_update_and_database_copy(tmp_path):
    root, new = tmp_path / "kbos", tmp_path / "rel" / "KBOS"
    _install(root)
    _release(new)
    z = tmp_path / "kbos-2026.11.02.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in new.rglob("*"):
            if f.is_file():
                zf.write(f, "KBOS/" + f.relative_to(new).as_posix())
    s = make_settings(tmp_path, paths={"data_dir": str(root / "data")})
    db = sqlite3.connect(str(s.db_path))
    db.execute("CREATE TABLE schema_migrations (name TEXT)")
    db.execute("INSERT INTO schema_migrations VALUES ('0001.sql')")
    db.commit()
    db.close()
    info = update.check(root, str(z))
    assert info["source"]["kind"] == "zip" and info["source"]["base"] == "KBOS"
    files = update._incoming(root, info["source"])
    m = update.backup(root, s, info["source"], files, stamp="t2")
    assert m["db_copy"] and sqlite3.connect(m["db_copy"]).execute("SELECT name FROM schema_migrations").fetchone() == ("0001.sql",)
    assert m["migrations"] == ["0001.sql"]
    update.apply(root, info["source"], files)
    assert (root / "app" / "src" / "core.py").read_text() == "new" and (root / ".env").read_text() == "SECRET=mine\n"


def test_command_check_and_refusals(tmp_path, monkeypatch):
    root, new = tmp_path / "kbos", tmp_path / "kbos-new"
    _install(root)
    _release(new)
    monkeypatch.setattr(update, "ROOT", root)
    s = make_settings(tmp_path, paths={"data_dir": str(root / "data")})
    out: list[str] = []
    a = SimpleNamespace(rollback=False, source=str(new), check=True, yes=False, no_build=True)
    assert update.run_update(a, s, out=out.append) == 0
    assert "2026.11.02 available" in out[0] and "Run `kbos update`" in out[-1]
    assert (root / "app" / "src" / "core.py").read_text() == "old"               # --check changes nothing
    a.check = False
    assert update.run_update(a, s, ask=lambda q: "n", out=out.append) == 1       # you said no: nothing happens
    assert (root / "app" / "src" / "core.py").read_text() == "old" and not (root / "data" / "updates").exists()
    a.source = str(root)
    out.clear()
    assert update.run_update(a, s, out=out.append) == 1 and "this KBOS folder itself" in out[0]
    a.source = ""
    out.clear()
    assert update.run_update(a, s, out=out.append) == 1 and "pass --from" in out[0]


def test_bad_sources(tmp_path):
    (tmp_path / "x").mkdir()
    with pytest.raises(update.UpdateError, match="no VERSION"):
        update.source(tmp_path, str(tmp_path / "x"))
    z = tmp_path / "bad.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("readme.txt", "hi")
    with pytest.raises(update.UpdateError, match="not a KBOS release"):
        update.source(tmp_path, str(z))


def test_update_waits_for_a_running_job(tmp_path, monkeypatch):
    import os

    root, new = tmp_path / "kbos", tmp_path / "kbos-new"
    _install(root)
    _release(new)
    monkeypatch.setattr(update, "ROOT", root)
    s = make_settings(tmp_path, paths={"data_dir": str(root / "data")})
    (root / "data" / "job.lock").write_text(f"{os.getpid()}\nSync\n", encoding="utf-8")   # a live job holds the slot
    out: list[str] = []
    a = SimpleNamespace(rollback=False, source=str(new), check=False, yes=True, no_build=True)
    assert update.run_update(a, s, out=out.append) == 1 and "background job" in out[-1]
    assert (root / "app" / "src" / "core.py").read_text() == "old" and not (root / "data" / "updates").exists()
