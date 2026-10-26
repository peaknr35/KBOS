"""AES-256-GCM per chunk. The master key is `KBOS_STORAGE_KEY` (base64 of 32 bytes) — lose it and the files are gone.

Each chunk blob is `MAGIC + nonce(12) + ciphertext+tag`, so a blob still says how to decrypt it if the index is lost.
The associated data binds a chunk to its file id and position: chunks can't be swapped or reordered unnoticed.
"""

from __future__ import annotations

import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import secret

KEY_ENV = "KBOS_STORAGE_KEY"
MAGIC = b"KBOS1"
NONCE_LEN = 12
OVERHEAD = len(MAGIC) + NONCE_LEN + 16          # magic + nonce + GCM tag


class DecryptError(Exception):
    """Wrong key, or the chunk was altered."""


def generate_key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def parse_key(value: str) -> bytes | None:
    try:
        key = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError):
        return None
    return key if len(key) == 32 else None


def load_key() -> bytes | None:
    """The master key from .env, or None when unset/invalid. Never log the result."""
    return parse_key(secret(KEY_ENV)) if secret(KEY_ENV) else None


def _aad(file_id: str, index: int) -> bytes:
    return f"{file_id}:{index}".encode()


def encrypt_chunk(key: bytes, file_id: str, index: int, data: bytes) -> tuple[bytes, bytes]:
    """Returns (blob, nonce)."""
    nonce = os.urandom(NONCE_LEN)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, data, _aad(file_id, index)), nonce


def decrypt_chunk(key: bytes, file_id: str, index: int, blob: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        raise DecryptError("not a KBOS chunk")
    nonce, body = blob[len(MAGIC):len(MAGIC) + NONCE_LEN], blob[len(MAGIC) + NONCE_LEN:]
    try:
        return AESGCM(key).decrypt(nonce, body, _aad(file_id, index))
    except InvalidTag as exc:
        raise DecryptError("decryption failed — wrong KBOS_STORAGE_KEY or a damaged chunk") from exc
