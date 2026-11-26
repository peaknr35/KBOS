#!/usr/bin/env python3
"""
ledger.py — hash-chained provenance ledger + quarantine sealing.

Every pipeline event (fetch, scan, spec freeze, seal, rebuild start/end,
unseal, copy-detect, signature, preflight) is appended as one JSON line.
Each entry stores the SHA-256 of the previous entry, so editing or deleting
any past line breaks the chain and `verify` reports exactly where.

Sealing turns the clean-room claim from an assertion into evidence:
  seal    -> quarantine is packed into <name>.sealed.tar.gz, its SHA-256 is
             logged, and the readable directory is DELETED. During stage 07
             there is nothing on disk to read.
  unseal  -> restores it (needed for stage 08 Docker diff). Logged. If an
             unseal happens between rebuild-start and rebuild-end, the
             certificate records that the clean-room window was broken.

Tamper-evident, not tamper-proof: someone could rewrite the whole file.
`head` prints the latest hash; commit it in your rebuild repo (or anywhere
public) to anchor the chain at a point in time.

Usage:
    python ledger.py append  --ledger L --event NAME [--data JSON]
    python ledger.py verify  --ledger L
    python ledger.py head    --ledger L
    python ledger.py seal    --ledger L --quarantine DIR [--vault DIR]
    python ledger.py unseal  --ledger L --archive FILE --reason TEXT
    python ledger.py sign    --ledger L --name "Full Name" --cert FILE
    python ledger.py window  --ledger L        # clean-room window report (JSON)
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import shutil
import socket
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _canon(entry: dict) -> bytes:
    return json.dumps(entry, sort_keys=True, separators=(",", ":")).encode()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def sha256_tree(d: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(d.rglob("*")):
        if p.is_file() and not p.is_symlink():
            h.update(p.relative_to(d).as_posix().encode() + b"\0")
            h.update(sha256_file(p).encode())
    return h.hexdigest()


SPEC_FILES = ("ARCHITECTURE.md", "SPEC.md", "DEPENDENCIES.md", "PROMPTS.md")


def spec_hash(spec_dir: Path) -> str:
    """Hash of exactly the four spec documents (not lint reports or other output)."""
    h = hashlib.sha256()
    for n in SPEC_FILES:
        p = Path(spec_dir) / n
        h.update(n.encode() + b"\0" + (sha256_file(p).encode() if p.exists() else b"missing"))
    return h.hexdigest()


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def append(path: Path, event: str, data: dict | None = None) -> dict:
    entries = read(path)
    prev = entries[-1]["hash"] if entries else GENESIS
    body = {
        "seq": len(entries),
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "data": data or {},
        "actor": f"{getpass.getuser()}@{socket.gethostname()}",
        "prev": prev,
    }
    body["hash"] = hashlib.sha256(_canon(body)).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(body, sort_keys=True) + "\n")
    return body


def verify(path: Path) -> tuple[bool, str]:
    prev = GENESIS
    for i, e in enumerate(read(path)):
        claimed = e.get("hash")
        body = {k: v for k, v in e.items() if k != "hash"}
        if body.get("prev") != prev:
            return False, f"chain broken at seq {i}: prev mismatch"
        if hashlib.sha256(_canon(body)).hexdigest() != claimed:
            return False, f"entry {i} ({e.get('event')}) was modified"
        if body.get("seq") != i:
            return False, f"sequence gap at {i}"
        prev = claimed
    return True, f"ok ({len(read(path))} entries, head {prev[:16]})"


def seal(path: Path, quarantine: Path, vault: Path | None) -> dict:
    quarantine = quarantine.resolve()
    if not quarantine.is_dir():
        raise SystemExit(f"not a directory: {quarantine}")
    vault = (vault or quarantine.parent).resolve()
    vault.mkdir(parents=True, exist_ok=True)
    tree = sha256_tree(quarantine)
    archive = vault / f"{quarantine.name}.sealed.tar.gz"
    with tarfile.open(archive, "w:gz") as t:
        t.add(quarantine, arcname=quarantine.name)
    arc_sha = sha256_file(archive)
    archive.chmod(0o400)
    for dp, dns, fns in os.walk(quarantine):           # make removable
        os.chmod(dp, 0o755)
        for f in fns:
            fp = os.path.join(dp, f)
            if not os.path.islink(fp):
                os.chmod(fp, 0o644)
    shutil.rmtree(quarantine)
    return append(path, "seal", {"quarantine": str(quarantine), "archive": str(archive),
                                 "archive_sha256": arc_sha, "tree_sha256": tree})


def unseal(path: Path, archive: Path, reason: str) -> dict:
    archive = archive.resolve()
    sealed = [e for e in read(path) if e["event"] == "seal" and e["data"].get("archive") == str(archive)]
    actual = sha256_file(archive)
    intact = bool(sealed) and sealed[-1]["data"]["archive_sha256"] == actual
    with tarfile.open(archive, "r:gz") as t:
        kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
        t.extractall(archive.parent, **kw)
    restored = archive.parent / archive.name.replace(".sealed.tar.gz", "")
    for dp, dns, fns in os.walk(restored, topdown=False):
        for f in fns:
            os.chmod(os.path.join(dp, f), 0o444)
        os.chmod(dp, 0o555)
    return append(path, "unseal", {"archive": str(archive), "archive_sha256": actual,
                                   "archive_intact": intact, "reason": reason})


def window(path: Path) -> dict:
    """Describe the clean-room window: was the source sealed for all of stage 07?"""
    ev = read(path)
    starts = [e for e in ev if e["event"] == "rebuild-start"]
    ends = [e for e in ev if e["event"] == "rebuild-end"]
    if not starts or not ends:
        return {"status": "incomplete", "detail": "rebuild-start/rebuild-end not both logged"}
    s, e = starts[0]["seq"], ends[-1]["seq"]
    seals_before = [x for x in ev if x["event"] == "seal" and x["seq"] < s]
    unseals_during = [x for x in ev if x["event"] == "unseal" and s < x["seq"] < e]
    unsealed_at_start = False
    last_state = None
    for x in ev:
        if x["seq"] >= s:
            break
        if x["event"] in ("seal", "unseal"):
            last_state = x["event"]
    unsealed_at_start = last_state != "seal"
    ok = bool(seals_before) and not unseals_during and not unsealed_at_start
    return {
        "status": "intact" if ok else "broken",
        "rebuild_start": starts[0]["ts"], "rebuild_end": ends[-1]["ts"],
        "sealed_before_start": bool(seals_before) and not unsealed_at_start,
        "unseals_during_rebuild": [{"ts": x["ts"], "reason": x["data"].get("reason")} for x in unseals_during],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["append", "verify", "head", "seal", "unseal", "sign", "window"])
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--event")
    ap.add_argument("--data", default="{}")
    ap.add_argument("--quarantine", type=Path)
    ap.add_argument("--vault", type=Path)
    ap.add_argument("--archive", type=Path)
    ap.add_argument("--reason", default="")
    ap.add_argument("--name")
    ap.add_argument("--cert", type=Path)
    a = ap.parse_args()

    if a.cmd == "append":
        e = append(a.ledger, a.event, json.loads(a.data))
        print(e["hash"])
    elif a.cmd == "verify":
        ok, msg = verify(a.ledger)
        print(("OK: " if ok else "TAMPERED: ") + msg)
        return 0 if ok else 1
    elif a.cmd == "head":
        ev = read(a.ledger)
        print(ev[-1]["hash"] if ev else GENESIS)
    elif a.cmd == "seal":
        e = seal(a.ledger, a.quarantine, a.vault)
        print(f"sealed -> {e['data']['archive']} ({e['data']['archive_sha256'][:16]})")
    elif a.cmd == "unseal":
        if not a.reason:
            raise SystemExit("--reason is required (it is recorded in the ledger)")
        e = unseal(a.ledger, a.archive, a.reason)
        print(f"unsealed (intact={e['data']['archive_intact']}) — logged at seq {e['seq']}")
    elif a.cmd == "sign":
        if not a.name or not a.cert or not a.cert.exists():
            raise SystemExit("--name and an existing --cert are required")
        e = append(a.ledger, "sign", {"name": a.name, "cert_sha256": sha256_file(a.cert)})
        print(f"signed by {a.name} at {e['ts']} — cert hash {e['data']['cert_sha256'][:16]}")
    elif a.cmd == "window":
        print(json.dumps(window(a.ledger), indent=2))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
