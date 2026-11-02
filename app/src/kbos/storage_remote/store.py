"""RemoteStore: put a file into the Telegram channel (chunked + encrypted) and get it back byte-identical.

Off until `.env` has TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID and a valid KBOS_STORAGE_KEY (`status()` says what's missing).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from typing import BinaryIO, Callable

import httpx

from ..config import secret
from ..storage import Database, new_id, now, row, rows, tx
from .crypto import KEY_ENV, decrypt_chunk, encrypt_chunk, load_key
from .telegram import TelegramClient

CHUNK_SIZE = 19 * 1024 * 1024        # bots may download ≤ 20 MB per file; 19 MiB + 33 bytes of crypto overhead fits
TOKEN_ENV, CHANNEL_ENV = "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHANNEL_ID"
REQUIRED = (TOKEN_ENV, CHANNEL_ENV, KEY_ENV)
MANIFEST_ID = "manifest"            # AAD id of the pinned disaster-recovery manifest


class StorageDisabled(Exception):
    pass


class IntegrityError(Exception):
    pass


def missing() -> list[str]:
    """Which .env variables are absent (or, for the key, invalid). Never returns values."""
    out = [n for n in (TOKEN_ENV, CHANNEL_ENV) if not secret(n)]
    if load_key() is None:
        out.append(KEY_ENV)
    return out


def enabled(settings=None) -> bool:
    """Set up, and (when settings are given) allowed by the privacy level (M64)."""
    if settings is not None:
        from ..privacy import outbound
        if outbound(settings, "telegram"):
            return False
    return not missing()


def _read_state(path: Path | None, name: str, size: int, chunk_size: int, channel) -> dict:
    """The saved progress of an interrupted upload of this same file (same name, size, chunking, channel), else {}."""
    if path is None or not path.exists():
        return {}
    try:
        s = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    same = (s.get("name"), s.get("size"), s.get("chunk_size"), str(s.get("channel"))) == (name, size, chunk_size, str(channel))
    return s if same and s.get("file_id") else {}


def _write_state(path: Path, state: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")              # written whole, then swapped in: never half a file
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, path)


def iter_chunks(f: BinaryIO, size: int = CHUNK_SIZE):
    while True:
        block = f.read(size)
        if not block:
            return
        yield block


class RemoteStore:
    def __init__(self, db: Database, data_dir: Path, transport: httpx.BaseTransport | None = None,
                 client: TelegramClient | None = None, chunk_size: int = CHUNK_SIZE, settings=None, **client_kw):
        self.db, self.data_dir, self.chunk_size = db, Path(data_dir), chunk_size
        self._client, self._transport, self._client_kw, self.settings = client, transport, client_kw, settings

    # ------------------------------------------------------------ setup
    @property
    def enabled(self) -> bool:
        return enabled(self.settings)

    def _require(self) -> tuple[TelegramClient, bytes]:
        if self.settings is not None:
            from ..privacy import outbound
            if why := outbound(self.settings, "telegram"):
                raise StorageDisabled(f"Telegram storage is off: {why}")
        gone = missing()
        if gone:
            raise StorageDisabled("Telegram storage is off — set " + ", ".join(gone) + " in .env (see docs/operations/telegram-storage.md)")
        if self._client is None:
            self._client = TelegramClient(secret(TOKEN_ENV), secret(CHANNEL_ENV), transport=self._transport, **self._client_kw)
        return self._client, load_key()  # type: ignore[return-value]

    # ------------------------------------------------------------ index
    def list(self, kind: str | None = None, limit: int = 200) -> list[dict]:
        q, p = "SELECT * FROM remote_files", []
        if kind:
            q, p = q + " WHERE kind=?", [kind]
        out = rows(self.db.conn.execute(q + " ORDER BY created_at DESC, rowid DESC LIMIT ?", p + [limit]).fetchall(),
                   ("chunks", "meta"))
        for r in out:
            r["chunk_count"] = len(r.pop("chunks"))
        return out

    def get(self, file_id: str) -> dict | None:
        return row(self.db.conn.execute("SELECT * FROM remote_files WHERE id=?", (file_id,)).fetchone(), ("chunks", "meta"))

    def latest_for(self, kind: str, ref: str) -> dict | None:
        return row(self.db.conn.execute("SELECT * FROM remote_files WHERE kind=? AND ref=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                                        (kind, ref)).fetchone(), ("chunks", "meta"))

    def status(self) -> dict:
        r = self.db.conn.execute("SELECT kind, COUNT(*) n, COALESCE(SUM(size),0) b FROM remote_files GROUP BY kind").fetchall()
        return {"enabled": self.enabled, "missing": missing(), "chunk_size": self.chunk_size,
                "by_kind": {x["kind"]: {"files": x["n"], "bytes": x["b"]} for x in r},
                "files": sum(x["n"] for x in r), "bytes": sum(x["b"] for x in r)}

    def set_local_state(self, file_id: str, state: str) -> None:
        self.db.conn.execute("UPDATE remote_files SET local_state=? WHERE id=?", (state, file_id))

    def forget(self, file_id: str, delete_remote: bool = True) -> None:
        """Drop from the index (and, best effort, delete the channel messages)."""
        f = self.get(file_id)
        if not f:
            return
        if delete_remote and self.enabled:
            client, _ = self._require()
            for c in f["chunks"]:
                client.delete_message(c["message_id"])
        self.db.conn.execute("DELETE FROM remote_files WHERE id=?", (file_id,))

    # ------------------------------------------------------------ upload
    def upload_file(self, path: Path | str, name: str | None = None, kind: str = "file", ref: str | None = None,
                    meta: dict | None = None, on_chunk: Callable[[int, int], None] | None = None,
                    resume: Path | None = None) -> dict:
        """resume: a small JSON file that remembers the chunks already sent, so a restart carries on where it stopped
        instead of sending a big file again from the first chunk. Deleted once the upload is recorded."""
        path = Path(path)
        size = path.stat().st_size
        with path.open("rb") as f:
            return self._upload(f, size, name or path.name, self._display_path(path), kind, ref, meta, on_chunk, resume)

    def upload_bytes(self, data: bytes, name: str, kind: str = "file", ref: str | None = None, meta: dict | None = None) -> dict:
        import io
        return self._upload(io.BytesIO(data), len(data), name, "", kind, ref, meta, None)

    def _upload(self, f: BinaryIO, size: int, name: str, src: str, kind: str, ref: str | None, meta: dict | None,
                on_chunk: Callable[[int, int], None] | None, resume: Path | None = None) -> dict:
        client, key = self._require()
        state = _read_state(resume, name, size, self.chunk_size, client.channel_id)
        file_id = state.get("file_id") or new_id("rf")
        total = max(1, -(-size // self.chunk_size))
        digest, chunks = hashlib.sha256(), list(state.get("chunks") or [])
        for i, block in enumerate(iter_chunks(f, self.chunk_size)):
            digest.update(block)
            if i < len(chunks):                  # sent before a restart: only re-read for the checksum
                continue
            blob, nonce = encrypt_chunk(key, file_id, i, block)
            msg_id, tg_file = client.send_document(blob, f"{file_id}.{i:04d}.kbos", caption=f"kbos {file_id} {i + 1}/{total}")
            chunks.append({"i": i, "message_id": msg_id, "file_id": tg_file,
                           "nonce": base64.b64encode(nonce).decode(), "size": len(block)})
            if resume is not None:
                _write_state(resume, {"file_id": file_id, "name": name, "size": size, "chunk_size": self.chunk_size,
                                      "channel": client.channel_id, "chunks": chunks})
            if on_chunk:
                on_chunk(i + 1, total)
        rec = {"id": file_id, "kind": kind, "name": name, "path": src, "ref": ref, "size": size,
               "sha256": digest.hexdigest(), "chunks": chunks, "channel": client.channel_id, "local_state": "local",
               "meta": meta or {}, "created_at": now()}
        with tx(self.db.conn):
            self.db.conn.execute(
                "INSERT INTO remote_files (id, kind, name, path, ref, size, sha256, chunks, channel, local_state, meta, created_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (file_id, kind, name, src, ref, size, rec["sha256"], json.dumps(chunks), client.channel_id, "local",
                 json.dumps(rec["meta"]), rec["created_at"]))
        if resume is not None:
            resume.unlink(missing_ok=True)
        return rec

    def _display_path(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.data_dir.resolve()).as_posix()
        except ValueError:
            return str(path)

    # ------------------------------------------------------------ restore
    def restore_to(self, file_id: str, out: Path | str, on_chunk: Callable[[int, int], None] | None = None) -> Path:
        """Download, decrypt, verify sha256, then atomically write `out`."""
        f = self.get(file_id)
        if not f:
            raise KeyError(file_id)
        client, key = self._require()
        return _download_to(client, key, f, Path(out), on_chunk)

    # ------------------------------------------------------------ disaster recovery
    def pin_manifest(self, rec: dict) -> bool:
        """Pin an encrypted manifest of `rec` (the newest DB snapshot) in the channel, so `recover_db` needs only .env."""
        client, key = self._require()
        body = json.dumps({"kind": "kbos-manifest", "file": {**{k: rec[k] for k in ("id", "name", "size", "sha256", "chunks")},
                                                             **({"compressed": "gzip"} if _compressed(rec) else {})}})
        blob, _ = encrypt_chunk(key, MANIFEST_ID, 0, body.encode())
        msg_id, _ = client.send_document(blob, "kbos-manifest.kbos", caption="kbos manifest")
        return client.pin(msg_id)

    def recover_db(self, out: Path | str) -> dict:
        """No index at hand (new machine, lost DB): read the pinned manifest and restore the snapshot it names."""
        client, key = self._require()
        tg_file = client.pinned_document()
        if not tg_file:
            raise KeyError("no pinned KBOS manifest in the channel")
        m = json.loads(decrypt_chunk(key, MANIFEST_ID, 0, client.download(tg_file)))
        f = m["file"]
        _download_to(client, key, f, Path(out))
        return {"id": f["id"], "name": f["name"], "size": f["size"], "path": str(out)}

    def restore_bytes(self, file_id: str) -> bytes:
        import tempfile
        with tempfile.TemporaryDirectory(dir=self._tmp_dir()) as d:
            return self.restore_to(file_id, Path(d) / "f").read_bytes()

    def _tmp_dir(self) -> Path:
        p = self.data_dir / "tmp"
        p.mkdir(parents=True, exist_ok=True)
        return p


def _download_to(client: TelegramClient, key: bytes, f: dict, out: Path,
                 on_chunk: Callable[[int, int], None] | None = None) -> Path:
    """Fetch + decrypt every chunk of index record `f` into `out` (atomic; sha256 must match)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp, digest = out.with_name(out.name + ".part"), hashlib.sha256()
    try:
        with tmp.open("wb") as w:
            for n, c in enumerate(sorted(f["chunks"], key=lambda c: c["i"])):
                block = decrypt_chunk(key, f["id"], c["i"], client.download(c["file_id"]))
                digest.update(block)
                w.write(block)
                if on_chunk:
                    on_chunk(n + 1, len(f["chunks"]))
        if digest.hexdigest() != f["sha256"]:
            raise IntegrityError(f"{f['id']}: restored bytes don't match the stored sha256")
        if _compressed(f):                     # a gzip-compressed snapshot comes back as the database itself
            import gzip
            import shutil
            unz = out.with_name(out.name + ".unz")
            with gzip.open(tmp, "rb") as src, unz.open("wb") as dst:
                shutil.copyfileobj(src, dst, 4 << 20)
            os.replace(unz, out)
        else:
            os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    return out


def _compressed(f: dict) -> bool:
    meta = f.get("meta") if isinstance(f.get("meta"), dict) else {}
    return (meta or {}).get("compressed") == "gzip" or f.get("compressed") == "gzip"
