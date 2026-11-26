"""Encryption at rest (M62): with the `secure` extra and KBOS_DB_KEY, the database file is unreadable without the key,
everything else works the same, and encrypt-db / decrypt-db convert an existing file only when every row made it."""

import pytest

from kbos.services import Services
from kbos.storage import encrypt as E
from kbos.storage.db import DB_KEY_ENV, DatabaseLocked, is_encrypted, open_file
from tests.conftest import make_settings

pytest.importorskip("sqlcipher3")


def _svc(tmp_path, name="kbos.sqlite"):
    return Services(make_settings(tmp_path), db_path=tmp_path / name)


def test_a_new_database_with_a_key_is_encrypted_and_works(tmp_path, monkeypatch):
    monkeypatch.setenv(DB_KEY_ENV, "correct horse battery staple")
    svc = _svc(tmp_path)
    svc.memory.remember("I live in Lisbon", kind="fact")
    assert "Lisbon" in svc.memory.recall("where do I live").text
    svc.db.conn.close()
    path = tmp_path / "kbos.sqlite"
    assert is_encrypted(path) and b"Lisbon" not in path.read_bytes()
    monkeypatch.delenv(DB_KEY_ENV)
    with pytest.raises(DatabaseLocked, match="encrypted"):
        _svc(tmp_path).db
    monkeypatch.setenv(DB_KEY_ENV, "wrong")
    with pytest.raises(DatabaseLocked, match="wrong key"):
        _svc(tmp_path).db


def test_encrypt_db_then_decrypt_db_round_trip(tmp_path, monkeypatch):
    svc = _svc(tmp_path)
    svc.memory.remember("I live in Lisbon", kind="fact")
    svc.knowledge.ingest_text("Price sheet", "# Price sheet\nThe weekend callout fee is 180 dollars.")
    svc.db.conn.close()
    path = tmp_path / "kbos.sqlite"
    monkeypatch.setenv(DB_KEY_ENV, "correct horse battery staple")
    with pytest.raises(DatabaseLocked, match="isn't encrypted yet"):
        _svc(tmp_path).db
    r = E.encrypt(path, "correct horse battery staple")
    assert is_encrypted(path) and r["rows"] > 0 and (tmp_path / r["plain_copy"]).exists()
    again = _svc(tmp_path)
    assert "Lisbon" in again.memory.recall("where do I live").text
    assert again.knowledge.search("callout fee")
    again.db.conn.close()
    assert open_file(path).execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 1
    E.decrypt(path, "correct horse battery staple")
    monkeypatch.delenv(DB_KEY_ENV)
    assert not is_encrypted(path) and "Lisbon" in _svc(tmp_path).memory.recall("where do I live").text


def test_a_backup_of_an_encrypted_database_stays_encrypted(tmp_path, monkeypatch):
    from kbos.storage.db import backup_file
    monkeypatch.setenv(DB_KEY_ENV, "correct horse battery staple")
    svc = _svc(tmp_path)
    svc.memory.remember("I live in Lisbon", kind="fact")
    backup_file(svc.db.conn, tmp_path / "copy.sqlite")
    assert is_encrypted(tmp_path / "copy.sqlite") and b"Lisbon" not in (tmp_path / "copy.sqlite").read_bytes()
