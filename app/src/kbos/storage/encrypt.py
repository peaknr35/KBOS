"""Turn encryption at rest on or off for an existing database (M62): `kbos secure encrypt-db | decrypt-db`.

Needs `pip install kbos[secure]` (SQLCipher) and KBOS_DB_KEY in .env. Stop KBOS first (the file is swapped).

    encrypt(path, key)   plain -> encrypted: a consistent plain copy is kept next to it until you delete it, the data
                         is exported into a new encrypted file, every table's row count is compared, then the files swap
    decrypt(path, key)   the reverse, keeping the encrypted file as a copy

Nothing is swapped unless every table has the same number of rows on both sides.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path

from .db import DatabaseLocked, _cipher, _open_encrypted, _quote, is_encrypted


def _tables(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                                       "AND sql NOT LIKE 'CREATE VIRTUAL TABLE%'")]


def _counts(conn) -> dict[str, int]:
    return {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in _tables(conn)}


def _need(key: str) -> None:
    if _cipher is None:
        raise DatabaseLocked("SQLCipher isn't installed: pip install kbos[secure]")
    if not key:
        raise DatabaseLocked("set KBOS_DB_KEY in .env first (a long random passphrase; keep a copy somewhere safe)")


def _swap(path: Path, new: Path, keep_as: Path) -> None:
    for side in ("-wal", "-shm"):
        Path(str(path) + side).unlink(missing_ok=True)
    os.replace(path, keep_as)
    os.replace(new, path)


def encrypt(path: Path | str, key: str) -> dict:
    path = Path(path)
    _need(key)
    if is_encrypted(path):
        raise DatabaseLocked(f"{path.name} is already encrypted")
    plain = sqlite3.connect(str(path))
    plain.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    before = _counts(plain)
    plain.close()
    new = path.with_name(path.name + ".encrypting")
    new.unlink(missing_ok=True)
    conn = _cipher.connect(str(path))                       # SQLCipher reads a plain file when no key is given
    conn.execute(f"ATTACH DATABASE {_quote(str(new))} AS enc KEY {_quote(key)}")
    conn.execute("SELECT sqlcipher_export('enc')")
    conn.execute("DETACH DATABASE enc")
    conn.close()
    check = _open_encrypted(new, key)
    after = _counts(check)
    check.close()
    if after != before:
        new.unlink(missing_ok=True)
        raise DatabaseLocked("row counts differ after encrypting; nothing was changed")
    keep = path.with_name(f"{path.stem}.plain-{date.today().isoformat()}{path.suffix}")
    _swap(path, new, keep)
    return {"tables": len(after), "rows": sum(after.values()), "plain_copy": str(keep)}


def decrypt(path: Path | str, key: str) -> dict:
    path = Path(path)
    _need(key)
    if not is_encrypted(path):
        raise DatabaseLocked(f"{path.name} isn't encrypted")
    conn = _open_encrypted(path, key)
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    before = _counts(conn)
    new = path.with_name(path.name + ".decrypting")
    new.unlink(missing_ok=True)
    conn.execute(f"ATTACH DATABASE {_quote(str(new))} AS plain KEY ''")
    conn.execute("SELECT sqlcipher_export('plain')")
    conn.execute("DETACH DATABASE plain")
    conn.close()
    check = sqlite3.connect(str(new))
    after = _counts(check)
    check.close()
    if after != before:
        new.unlink(missing_ok=True)
        raise DatabaseLocked("row counts differ after decrypting; nothing was changed")
    keep = path.with_name(f"{path.stem}.encrypted-{date.today().isoformat()}{path.suffix}")
    _swap(path, new, keep)
    return {"tables": len(after), "rows": sum(after.values()), "encrypted_copy": str(keep)}
