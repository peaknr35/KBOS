#!/usr/bin/env python3
"""
rev_asar.py — read and safely extract Electron ASAR archives. Nothing inside is executed.

ASAR layout (Chromium Pickle):
    [u32 4][u32 header_size][u32 payload][u32 json_len][json ...pad to 4][file data...]
File data for an entry starts at 8 + header_size + int(entry.offset).
Entries marked "unpacked" live beside the archive in <name>.asar.unpacked/.

Usage:
    python rev_asar.py list    app.asar
    python rev_asar.py extract app.asar <new-empty-dir>
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

MAX_HEADER = 64 * 1024 * 1024
MAX_TOTAL = 2 * 1024 * 1024 * 1024
MAX_FILES = 200_000


class AsarError(ValueError):
    pass


def read_header(path: Path) -> tuple[dict, int]:
    with open(path, "rb") as f:
        head = f.read(16)
        if len(head) < 16:
            raise AsarError("too short to be an ASAR archive")
        four, header_size, _payload, json_len = struct.unpack("<IIII", head)
        if four != 4 or json_len > header_size or header_size > MAX_HEADER:
            raise AsarError("not an ASAR archive (bad pickle header)")
        raw = f.read(json_len)
    try:
        header = json.loads(raw.decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise AsarError(f"ASAR header is not valid JSON: {e}") from e
    if not isinstance(header, dict) or "files" not in header:
        raise AsarError("ASAR header has no 'files' table")
    return header, 8 + header_size


def _safe_name(name: str) -> bool:
    return bool(name) and name not in (".", "..") and "/" not in name and "\\" not in name and "\x00" not in name


def entries(header: dict, prefix: str = ""):
    """Yield (relpath, entry) for every file and link. Unsafe names raise."""
    for name, e in header.get("files", {}).items():
        if not _safe_name(name):
            raise AsarError(f"unsafe entry name in archive: {name!r}")
        rel = f"{prefix}{name}"
        if "files" in e:
            yield from entries(e, rel + "/")
        else:
            yield rel, e


def listing(path: Path) -> list[dict]:
    header, _ = read_header(path)
    out = []
    for rel, e in entries(header):
        out.append({"path": rel, "size": int(e.get("size", 0)), "unpacked": bool(e.get("unpacked")),
                    "link": e.get("link"), "executable": bool(e.get("executable"))})
    return out


def extract(path: Path, dest: Path) -> dict:
    """Extract every regular file into an empty folder. Links are recorded, never created."""
    dest = dest.resolve()
    if dest.exists() and any(dest.iterdir()):
        raise AsarError(f"destination must be new or empty: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    header, base = read_header(path)
    unpacked_dir = path.with_name(path.name + ".unpacked")
    total, n, links, missing, integrity_bad = 0, 0, [], [], []
    size_on_disk = path.stat().st_size
    with open(path, "rb") as f:
        for rel, e in entries(header):
            if "link" in e:
                links.append({"path": rel, "target": e["link"]})
                continue
            n += 1
            size = int(e.get("size", 0))
            total += size
            if n > MAX_FILES or total > MAX_TOTAL:
                raise AsarError("archive exceeds the extraction caps")
            out = (dest / rel).resolve()
            if not str(out).startswith(str(dest)):
                raise AsarError(f"path escapes destination: {rel}")
            out.parent.mkdir(parents=True, exist_ok=True)
            if e.get("unpacked"):
                src = unpacked_dir / rel
                if src.is_file() and not src.is_symlink():
                    out.write_bytes(src.read_bytes()[:size or None])
                else:
                    missing.append(rel)
                continue
            off = base + int(e.get("offset", "0"))
            if off + size > size_on_disk:
                raise AsarError(f"entry runs past the end of the archive: {rel}")
            f.seek(off)
            data = f.read(size)
            want = (e.get("integrity") or {}).get("hash")
            if want and (e.get("integrity") or {}).get("algorithm", "SHA256").upper() == "SHA256":
                if hashlib.sha256(data).hexdigest() != want:
                    integrity_bad.append(rel)
            out.write_bytes(data)
    return {"files": n, "bytes": total, "links": links, "unpacked_missing": missing, "integrity_mismatch": integrity_bad}


def pack(src: Path, out: Path, unpack: tuple[str, ...] = ()) -> None:
    """Minimal packer (used by tests and fixtures). Files matching `unpack` suffixes go to .asar.unpacked/."""
    tree: dict = {"files": {}}
    blobs, offset = [], 0
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src).parts
        node = tree
        for part in rel[:-1]:
            node = node["files"].setdefault(part, {"files": {}})
        data = p.read_bytes()
        if any(p.name.endswith(s) for s in unpack):
            node["files"][rel[-1]] = {"size": len(data), "unpacked": True}
            dst = out.with_name(out.name + ".unpacked") / Path(*rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            continue
        node["files"][rel[-1]] = {"size": len(data), "offset": str(offset),
                                  "integrity": {"algorithm": "SHA256", "hash": hashlib.sha256(data).hexdigest()}}
        blobs.append(data)
        offset += len(data)
    js = json.dumps(tree, separators=(",", ":")).encode()
    pad = (4 - len(js) % 4) % 4
    header = struct.pack("<II", 4 + len(js) + pad, len(js)) + js + b"\0" * pad
    out.write_bytes(struct.pack("<II", 4, len(header)) + header + b"".join(blobs))


def is_asar(path: Path) -> bool:
    try:
        read_header(path)
        return True
    except (AsarError, OSError):
        return False


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] not in ("list", "extract"):
        print(__doc__, file=sys.stderr)
        return 2
    p = Path(sys.argv[2])
    if sys.argv[1] == "list":
        for e in listing(p):
            print(f"{e['size']:>10}  {'U ' if e['unpacked'] else '  '}{e['path']}{'  -> ' + e['link'] if e['link'] else ''}")
        return 0
    print(json.dumps(extract(p, Path(sys.argv[3])), indent=2))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
