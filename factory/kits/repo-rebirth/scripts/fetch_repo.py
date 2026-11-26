#!/usr/bin/env python3
"""
fetch_repo.py v3 — pull a GitHub repo into a read-only quarantine via the REST API.

Never `git clone`. Never executes anything. Hardening over v2:
  - download size cap and decompressed-size cap (tar bomb protection)
  - tarfile 'data' filter when available (blocks traversal, devices, setuid)
  - symlinks/hardlinks/devices refused
  - every file chmod 0444 (read-only AND non-executable), dirs 0555
  - SHA-256 of the tarball recorded for provenance
  - repo-meta.json (age, owner age, stars, forks, license) for scanner layer L8
  - entry appended to the hash-chained provenance ledger

Usage:
    python fetch_repo.py <owner/repo | URL> --out <quarantine_root>
        [--ref HEAD] [--manifest-out <dir>] [--ledger <ledger.jsonl>]
        [--max-download-mb 200] [--max-unpacked-mb 1000] [--max-files 50000]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import shutil
import subprocess
import tarfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

API = "https://api.github.com"


def gh(url: str, max_bytes: int | None = None) -> bytes:
    try:
        return _gh_http(url, max_bytes)
    except urllib.error.HTTPError as e:
        # 401/403/404/429: fall back to the gh CLI, which uses the user's own GitHub login
        if e.code in (401, 403, 404, 429) and shutil.which("gh"):
            path = url.replace(API + "/", "")
            r = subprocess.run(["gh", "api", path], capture_output=True, timeout=300)
            if r.returncode == 0:
                if max_bytes is not None and len(r.stdout) > max_bytes:
                    raise SystemExit(f"ERROR: download exceeds {max_bytes // 2**20} MB cap — refusing.")
                return r.stdout
        raise


def _gh_http(url: str, max_bytes: int | None = None) -> bytes:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "repo-rebirth-fetch/3.0",
    })
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=120) as r:
        if max_bytes is None:
            return r.read()
        buf = r.read(max_bytes + 1)
        if len(buf) > max_bytes:
            raise SystemExit(f"ERROR: download exceeds {max_bytes // 2**20} MB cap — refusing.")
        return buf


def parse_slug(s: str) -> tuple[str, str]:
    s = s.strip().rstrip("/")
    if "github.com/" in s:
        s = s.split("github.com/", 1)[1]
    parts = [p for p in s.split("/") if p]
    if len(parts) < 2:
        raise SystemExit(f"Could not parse repo: {s}")
    return parts[0], parts[1].removesuffix(".git")


def repo_meta(owner: str, repo: str) -> dict:
    meta: dict = {}
    try:
        r = json.loads(gh(f"{API}/repos/{owner}/{repo}"))
        meta = {
            "full_name": r.get("full_name"),
            "repo_created_at": r.get("created_at"),
            "pushed_at": r.get("pushed_at"),
            "stars": r.get("stargazers_count"),
            "forks": r.get("forks_count"),
            "open_issues": r.get("open_issues_count"),
            "archived": r.get("archived"),
            "fork": r.get("fork"),
            "license_spdx": (r.get("license") or {}).get("spdx_id"),
            "default_branch": r.get("default_branch"),
            "owner_type": (r.get("owner") or {}).get("type"),
        }
        o = json.loads(gh(f"{API}/users/{owner}"))
        meta["owner_created_at"] = o.get("created_at")
    except Exception as e:
        meta["error"] = f"{type(e).__name__}: {e}"
    return meta


def safe_extract(tar_bytes: bytes, dest: Path, max_unpacked: int, max_files: int) -> tuple[int, int, list[str]]:
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    refused: list[str] = []
    files = total = 0
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
        members = tar.getmembers()
        if not members:
            return 0, 0, refused
        prefix = members[0].name.split("/")[0] + "/"
        planned = sum(m.size for m in members if m.isfile())
        if planned > max_unpacked:
            raise SystemExit(f"ERROR: archive unpacks to {planned // 2**20} MB (> cap) — refusing.")
        if sum(1 for m in members if m.isfile()) > max_files:
            raise SystemExit("ERROR: archive has more files than --max-files — refusing.")
        for m in members:
            if m.name.rstrip("/") == prefix.rstrip("/"):
                continue  # the archive's own top-level directory
            if not m.name.startswith(prefix):
                refused.append(f"{m.name} (outside top dir)")
                continue
            m.name = m.name[len(prefix):]
            if not m.name:
                continue
            if m.issym() or m.islnk():
                refused.append(f"{m.name} (link)")
                continue
            if not (m.isfile() or m.isdir()):
                refused.append(f"{m.name} (special file)")
                continue
            target = (dest / m.name).resolve()
            if not str(target).startswith(str(dest) + os.sep):
                refused.append(f"{m.name} (path traversal)")
                continue
            m.mode = 0o644 if m.isfile() else 0o755   # never carry exec/setuid bits
            m.uid = m.gid = 0
            m.uname = m.gname = ""
            if hasattr(tarfile, "data_filter"):
                tar.extract(m, dest, filter="data")
            else:  # Python < 3.12: our own checks above are the guard
                tar.extract(m, dest)
            if m.isfile():
                files += 1
                total += m.size
    return files, total, refused


def lock(root: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for f in filenames:
            p = Path(dirpath) / f
            if not p.is_symlink():
                p.chmod(0o444)
        Path(dirpath).chmod(0o555)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--from-tarball", type=Path, help="Use a downloaded .tar.gz instead of the GitHub API (slug becomes a label; '-' to use the filename)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest-out", type=Path)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--max-download-mb", type=int, default=200)
    ap.add_argument("--max-unpacked-mb", type=int, default=1000)
    ap.add_argument("--max-files", type=int, default=50000)
    a = ap.parse_args()

    if a.from_tarball:
        # GitLab/Bitbucket/offline: an archive you downloaded (never a git clone)
        repo = re.sub(r"\.(tar\.gz|tgz)$", "", a.from_tarball.name)
        owner = "local"
        q = a.out / f"{repo}-source"
        if q.exists():
            print(f"ERROR: {q} exists.", file=sys.stderr)
            return 2
        tb = a.from_tarball.read_bytes()
        if len(tb) > a.max_download_mb * 2**20:
            raise SystemExit("ERROR: archive exceeds --max-download-mb")
        sha = "n/a (local archive)"
        source_label = a.slug if a.slug != "-" else str(a.from_tarball)
        meta = {"note": "local archive — no repository metadata"}
    else:
        owner, repo = parse_slug(a.slug)
        q = a.out / f"{repo}-source"
        if q.exists():
            print(f"ERROR: {q} exists. Remove it or choose another --out.", file=sys.stderr)
            return 2
        sha = json.loads(gh(f"{API}/repos/{owner}/{repo}/commits/{a.ref}"))["sha"]
        print(f"{owner}/{repo}@{a.ref} -> {sha}", file=sys.stderr)
        tb = gh(f"{API}/repos/{owner}/{repo}/tarball/{sha}", max_bytes=a.max_download_mb * 2**20)
        source_label = f"{owner}/{repo}"
        meta = None
    tb_sha = hashlib.sha256(tb).hexdigest()
    files, total, refused = safe_extract(tb, q, a.max_unpacked_mb * 2**20, a.max_files)
    lock(q)
    if meta is None:
        meta = repo_meta(owner, repo)

    mo = a.manifest_out or (a.out / "manifest")
    mo.mkdir(parents=True, exist_ok=True)
    (mo / "repo-meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    now = datetime.now(timezone.utc).isoformat()
    lines = [
        "# Fetch Manifest", "",
        f"**Source**: `{source_label}`",
        f"**Source URL**: " + (f"https://github.com/{owner}/{repo}" if owner != "local" else str(a.from_tarball)),
        f"**Ref requested**: `{a.ref}`",
        f"**Commit SHA**: `{sha}`",
        f"**Tarball SHA-256**: `{tb_sha}`",
        f"**Fetched at**: {now}",
        f"**Quarantine location**: `{q}`",
        f"**File count**: {files:,}",
        f"**Total bytes**: {total:,}",
        f"**Source license (GitHub-detected)**: {meta.get('license_spdx') or 'none detected'}",
        "",
        "## Method",
        "GitHub REST tarball. No git clone, no install, no execution. Links, devices and",
        "traversal paths refused. All files 0444 (no exec bits), directories 0555.",
        "",
        f"## Refused entries ({len(refused)})",
        *[f"- {r}" for r in refused[:100]],
    ]
    (mo / "fetch-manifest.md").write_text("\n".join(lines), encoding="utf-8")
    if a.ledger:
        ledger.append(a.ledger, "fetch", {
            "source": source_label, "commit": sha, "tarball_sha256": tb_sha,
            "quarantine": str(q), "files": files, "bytes": total})
    print(f"{files:,} files, {total:,} bytes, {len(refused)} refused. Manifest: {mo / 'fetch-manifest.md'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
