"""Telegram storage (M15) against a fake Bot API (httpx.MockTransport): chunking, crypto, round-trips, jobs."""

from __future__ import annotations

import base64
import io
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from kbos.jobs import current_jobs
from kbos.storage import now
from kbos.storage_remote import (DecryptError, RemoteStore, StorageDisabled, TelegramClient, TelegramError, archive,
                                 enabled, generate_key, missing)
from kbos.storage_remote.crypto import OVERHEAD, decrypt_chunk, encrypt_chunk, parse_key
from kbos.storage_remote.store import CHUNK_SIZE, iter_chunks

TOKEN = "123456789:" + "A" * 35


class FakeBotAPI:
    """Just enough of the Bot API: sendDocument, getFile, file download, getChat (pinned), pin, deleteMessage."""

    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.messages: dict[int, str] = {}
        self.pinned: int | None = None
        self.calls: list[str] = []
        self.fail_next: list[int] = []            # status codes to return before succeeding
        self.transport = httpx.MockTransport(self.handle)

    def handle(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path
        assert TOKEN in path
        method = path.rsplit("/", 1)[-1]
        self.calls.append(method if "/file/" not in path else "download")
        if self.fail_next:
            code = self.fail_next.pop(0)
            body = {"ok": False, "error_code": code, "parameters": {"retry_after": 1}} if code == 429 else {"ok": False}
            return httpx.Response(code, json=body)
        if "/file/" in path:
            return httpx.Response(200, content=self.files[path.rsplit("/", 1)[-1]])
        if method == "sendDocument":
            m = re.search(rb'name="document"; filename="[^"]*"\r\nContent-Type: application/octet-stream\r\n\r\n(.*?)\r\n--',
                          req.content, re.S)
            data = m.group(1)
            fid, mid = f"F{len(self.files)}", len(self.messages) + 1
            self.files[fid], self.messages[mid] = data, fid
            return httpx.Response(200, json={"ok": True, "result": {"message_id": mid, "document": {"file_id": fid}}})
        form = dict(x.split("=", 1) for x in req.content.decode().split("&")) if req.content else {}
        if method == "getFile":
            return httpx.Response(200, json={"ok": True, "result": {"file_path": form["file_id"]}})
        if method == "pinChatMessage":
            self.pinned = int(form["message_id"])
            return httpx.Response(200, json={"ok": True, "result": True})
        if method == "getChat":
            pm = {"document": {"file_id": self.messages[self.pinned]}} if self.pinned else None
            return httpx.Response(200, json={"ok": True, "result": {"id": -100, "pinned_message": pm}})
        if method == "deleteMessage":
            self.messages.pop(int(form["message_id"]), None)
            return httpx.Response(200, json={"ok": True, "result": True})
        return httpx.Response(404, json={"ok": False, "description": "unknown method"})


@pytest.fixture
def keys(monkeypatch):
    key = generate_key()
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "-1001234567890")
    monkeypatch.setenv("KBOS_STORAGE_KEY", key)
    return key


@pytest.fixture
def bot():
    return FakeBotAPI()


def client(bot, **kw):
    return TelegramClient(TOKEN, "-1001234567890", transport=bot.transport, send_interval=0, read_interval=0,
                          sleep=lambda s: None, **kw)


@pytest.fixture
def store(services, bot, keys):
    services._remote_store = RemoteStore(services.db, services.settings.data_dir, client=client(bot), chunk_size=1024)
    return services._remote_store


# ---------------------------------------------------------------- pure parts
def test_chunking_at_the_boundary():
    for size, expected in [(0, []), (1, [1]), (CHUNK_SIZE - 1, [CHUNK_SIZE - 1]), (CHUNK_SIZE, [CHUNK_SIZE]),
                           (CHUNK_SIZE + 1, [CHUNK_SIZE, 1])]:
        assert [len(c) for c in iter_chunks(io.BytesIO(b"x" * size))] == expected
    assert CHUNK_SIZE + OVERHEAD < 20_000_000           # each encrypted chunk stays under the Bot API's 20 MB download cap


def test_encrypt_decrypt_round_trip_and_binding():
    key = parse_key(generate_key())
    blob, nonce = encrypt_chunk(key, "rf_a", 0, b"secret notes")
    assert b"secret notes" not in blob and nonce in blob
    assert decrypt_chunk(key, "rf_a", 0, blob) == b"secret notes"
    with pytest.raises(DecryptError):
        decrypt_chunk(key, "rf_a", 1, blob)              # moved to another position
    with pytest.raises(DecryptError):
        decrypt_chunk(key, "rf_b", 0, blob)              # swapped into another file
    with pytest.raises(DecryptError):
        decrypt_chunk(parse_key(generate_key()), "rf_a", 0, blob)


def test_parse_key_rejects_bad_keys():
    assert parse_key("not base64!") is None
    assert parse_key(base64.b64encode(b"short").decode()) is None
    assert len(parse_key(generate_key())) == 32


# ---------------------------------------------------------------- on/off
def test_disabled_when_keys_missing(services, monkeypatch):
    assert not enabled() and set(missing()) == {"TELEGRAM_BOT_TOKEN", "TELEGRAM_CHANNEL_ID", "KBOS_STORAGE_KEY"}
    st = RemoteStore(services.db, services.settings.data_dir)
    with pytest.raises(StorageDisabled):
        st.upload_bytes(b"x", "x.txt")
    assert archive.sync_pass(services) == {"enabled": False}
    assert current_jobs(services.db.conn) == []          # no Jobs, no network while off
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "-100")
    monkeypatch.setenv("KBOS_STORAGE_KEY", "too-short")
    assert missing() == ["KBOS_STORAGE_KEY"]             # an invalid key counts as missing


# ---------------------------------------------------------------- round trips
def test_upload_then_restore_is_byte_identical(store, bot, tmp_path):
    data = os.urandom(1024 * 3 + 17)                      # 4 chunks at chunk_size=1024
    src = tmp_path / "notes.bin"
    src.write_bytes(data)
    rec = store.upload_file(src)
    assert len(rec["chunks"]) == 4 and rec["size"] == len(data)
    assert all(data[:64] not in blob for blob in bot.files.values())      # only ciphertext reached Telegram
    out = store.restore_to(rec["id"], tmp_path / "back.bin")
    assert out.read_bytes() == data
    listed = store.list()
    assert listed[0]["id"] == rec["id"] and listed[0]["chunk_count"] == 4
    assert store.status()["by_kind"]["file"]["bytes"] == len(data)


def test_empty_file_round_trip(store, tmp_path):
    rec = store.upload_bytes(b"", "empty.txt")
    assert store.restore_bytes(rec["id"]) == b""


def test_wrong_key_fails(store, monkeypatch, tmp_path):
    rec = store.upload_bytes(b"hello telegram", "h.txt")
    monkeypatch.setenv("KBOS_STORAGE_KEY", generate_key())
    with pytest.raises(DecryptError):
        store.restore_to(rec["id"], tmp_path / "x")
    assert not (tmp_path / "x").exists() and not (tmp_path / "x.part").exists()


def test_retries_rate_limit_and_server_errors(bot):
    waits = []
    c = TelegramClient(TOKEN, "-100", transport=bot.transport, send_interval=0, read_interval=0, sleep=waits.append)
    bot.fail_next = [429, 502]
    mid, fid = c.send_document(b"abc", "a.kbos")
    assert bot.files[fid] == b"abc" and bot.calls.count("sendDocument") == 3 and waits
    bot.fail_next = [500] * 5
    with pytest.raises(TelegramError) as exc:
        c.send_document(b"abc", "a.kbos")
    assert TOKEN not in str(exc.value)                    # the token is in every URL; never in errors


def test_throttle_spaces_sends():
    from kbos.storage_remote.telegram import Throttle
    t, slept = [0.0], []
    th = Throttle(3.0, sleep=lambda s: (slept.append(s), t.__setitem__(0, t[0] + s)), clock=lambda: t[0])
    th.wait(); th.wait()
    assert slept == [3.0]


# ---------------------------------------------------------------- jobs
def _finished_run(services, run_id: str, days_ago: float) -> None:
    t = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")
    services.db.conn.execute("INSERT INTO runs (id, kind, goal, status, created_at, updated_at, finished_at) VALUES (?,?,?,?,?,?,?)",
                             (run_id, "research", "g", "done", t, t, t))


def test_archive_evict_and_restore_on_open(services, store, bot):
    _finished_run(services, "run_old", days_ago=10)
    _finished_run(services, "run_new", days_ago=1)
    art_old = services.artifacts.save("run_old", None, "report", "Old report", "# old findings\n" * 200)
    services.artifacts.save("run_new", None, "report", "New report", "# new")
    archived = archive.archive_runs(services)
    assert {r["ref"] for r in archived} == {"run_old", "run_new"}
    assert archive.runs_to_archive(services) == []        # nothing changed → nothing to redo

    evicted = archive.evict_runs(services)
    runs = services.settings.data_dir / "runs"
    assert evicted == ["run_old"] and not (runs / "run_old").exists() and (runs / "run_new").exists()
    assert store.latest_for("run", "run_old")["local_state"] == "evicted"

    services.artifacts.remote_transport = bot.transport     # opening an artifact of the evicted run restores it
    assert services.artifacts.read(art_old["id"]) == "# old findings\n" * 200
    assert (runs / "run_old").is_dir() and store.latest_for("run", "run_old")["local_state"] == "local"
    names = {j["name"] for j in current_jobs(services.db.conn)}
    assert {"Archive runs to Telegram", "Free disk: evict archived runs"} <= names


def test_changed_run_is_rearchived_not_evicted(services, store):
    _finished_run(services, "run_x", days_ago=10)
    services.artifacts.save("run_x", None, "report", "R", "v1")
    archive.archive_runs(services)
    later = services.settings.data_dir / "runs" / "run_x" / "extra.md"
    later.write_text("added after archiving")
    os.utime(later, (later.stat().st_mtime + 60,) * 2)
    assert archive.runs_to_evict(services) == [] and archive.runs_to_archive(services) == ["run_x"]


def test_backup_keeps_30_and_recovers_from_pinned_manifest(services, store, bot, tmp_path, monkeypatch):
    monkeypatch.setattr(archive, "KEEP_BACKUPS", 2)
    services.memory  # touch the db so it has content
    services.db.conn.execute("INSERT INTO runs (id, kind, goal, status, created_at, updated_at) VALUES ('r1','research','marker goal','done',?,?)",
                             (now(), now()))
    recs = [archive.backup_db(services) for _ in range(3)]
    kept = store.list("db_backup")
    assert [k["id"] for k in kept] == [recs[2]["id"], recs[1]["id"]]
    snap = store.restore_to(recs[2]["id"], tmp_path / "snap.sqlite")
    assert sqlite3.connect(snap).execute("SELECT goal FROM runs WHERE id='r1'").fetchone()[0] == "marker goal"

    # disaster: the index is gone; .env + the pinned manifest are enough
    fresh = RemoteStore(services.db, tmp_path, client=client(bot))
    got = fresh.recover_db(tmp_path / "recovered.sqlite")
    assert got["id"] == recs[2]["id"] and (tmp_path / "recovered.sqlite").read_bytes() == snap.read_bytes()


def test_backup_due_once_a_day(services, store):
    assert archive.backup_due(services, now=datetime(2026, 1, 1, 1, 0))      # never backed up → now
    archive.backup_db(services)
    assert not archive.backup_due(services, now=datetime(2026, 1, 2, 4, 0))  # one in the last 23 h


def test_files_api_list_upload_download(services, store, keys):
    from fastapi.testclient import TestClient
    from kbos.api.app import create_app
    c = TestClient(create_app(services, embed_worker=False))
    r = c.post("/api/files", files={"file": ("plan.txt", b"the plan", "text/plain")})
    assert r.status_code == 200, r.text
    fid = r.json()["id"]
    listing = c.get("/api/files").json()
    assert listing["status"]["enabled"] and listing["files"][0]["name"] == "plan.txt"
    assert c.get(f"/api/files/{fid}").content == b"the plan"


def test_files_api_disabled(services):
    from fastapi.testclient import TestClient
    from kbos.api.app import create_app
    c = TestClient(create_app(services, embed_worker=False))
    assert c.get("/api/files").json()["status"]["enabled"] is False
    assert c.post("/api/files", files={"file": ("a.txt", b"a", "text/plain")}).status_code == 409


def test_store_init_write_puts_key_in_env_without_showing_it(tmp_path, monkeypatch, capsys):
    import argparse
    from kbos.cli import main as cli
    from kbos.storage_remote import crypto
    env = tmp_path / ".env"
    env.write_text("KBOS_API_TOKEN=abc\n", encoding="utf-8")
    monkeypatch.setattr("kbos.paths.ENV_FILE", env)
    monkeypatch.setenv(crypto.KEY_ENV, "x")             # recorded, so teardown removes the key cmd_store sets
    monkeypatch.delenv(crypto.KEY_ENV)
    cli.cmd_store(argparse.Namespace(action="init", write=True, target=None, out=None))
    line = next(x for x in env.read_text(encoding="utf-8").splitlines() if x.startswith(crypto.KEY_ENV + "="))
    key = line.split("=", 1)[1]
    assert crypto.parse_key(key) is not None
    assert key not in capsys.readouterr().out          # never on screen
    cli.cmd_store(argparse.Namespace(action="init", write=True, target=None, out=None))
    assert env.read_text(encoding="utf-8").count(crypto.KEY_ENV + "=") == 1   # an existing key is kept


def test_backup_is_compressed_and_restores_as_the_database(services, store, bot, tmp_path):
    services.db.conn.execute("INSERT INTO runs (id, kind, goal, status, created_at, updated_at) VALUES ('r9','research','zipped goal','done',?,?)",
                             (now(), now()))
    rec = archive.backup_db(services)
    assert rec["name"].endswith(".sqlite.gz") and rec["meta"]["compressed"] == "gzip"
    out = store.restore_to(rec["id"], tmp_path / "back.sqlite")
    assert rec["size"] < out.stat().st_size                                  # compressed on the way out, whole on the way back
    assert sqlite3.connect(out).execute("SELECT goal FROM runs WHERE id='r9'").fetchone()[0] == "zipped goal"
    fresh = RemoteStore(services.db, tmp_path, client=client(bot))           # disaster recovery unpacks it too
    fresh.recover_db(tmp_path / "recovered.sqlite")
    assert (tmp_path / "recovered.sqlite").read_bytes() == out.read_bytes()
    assert archive.pending_backup(services) is None                          # nothing left waiting


def test_a_cut_off_upload_resumes_from_the_last_chunk(services, bot, keys, monkeypatch, tmp_path):
    small = RemoteStore(services.db, services.settings.data_dir, client=client(bot), chunk_size=4096)
    services._remote_store = small
    services.db.conn.execute("CREATE TABLE IF NOT EXISTS filler (x TEXT)")
    services.db.conn.executemany("INSERT INTO filler VALUES (?)", [(os.urandom(64).hex(),) for _ in range(400)])
    sent = {"n": 0}
    real = small._client.send_document

    def flaky(data, filename, caption=""):
        if sent["n"] == 3:
            raise KeyboardInterrupt                                           # KBOS stopped mid-upload
        sent["n"] += 1
        return real(data, filename, caption)
    monkeypatch.setattr(small._client, "send_document", flaky)
    with pytest.raises(KeyboardInterrupt):
        archive.backup_db(services)
    snap = archive.pending_backup(services)
    assert snap is not None and archive.backup_due(services)                  # it's waiting to finish, not lost
    monkeypatch.setattr(small._client, "send_document", real)
    calls_before = bot.calls.count("sendDocument")
    rec = archive.backup_db(services)
    resent = bot.calls.count("sendDocument") - calls_before
    assert resent == len(rec["chunks"]) - 3 + 1                               # the rest, plus the pinned manifest
    assert small.restore_to(rec["id"], tmp_path / "r.sqlite").exists()


def test_the_upload_never_holds_the_job_slot(services, store, monkeypatch):
    from kbos.jobs import busy
    seen = []
    real = store._client.send_document

    def spy(data, filename, caption=""):
        if filename.endswith(".kbos") and "manifest" not in filename:
            seen.append(busy(services))
        return real(data, filename, caption)
    monkeypatch.setattr(store._client, "send_document", spy)
    archive.backup_db(services)
    assert seen and not any(seen)                                             # other jobs can run while it uploads
