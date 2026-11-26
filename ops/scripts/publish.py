"""Make (or refresh) the public copy of KBOS: tracked files only, scanned for personal data, one commit. Never pushes.

    python ops/scripts/publish.py --to ../KBOS-public            # create or sync, then commit
    python ops/scripts/publish.py --to ../KBOS-public --dry-run  # scan + list what would change, write nothing

What it does
  1. Takes the files git tracks (your gitignored `data/`, `.env`, `settings.toml`, wiki and `references-private/`
     are never candidates), minus DENY below.
  2. Scans every file for personal markers and secrets: your `.env` values (reported by key NAME only), your git
     email, your OS user folder, `github_owners` from your settings, common key formats, and any extra markers you
     list one per line in `data/publish-markers.txt` (private). Any hit stops the publish.
  3. Copies into the target folder (removing files that no longer exist), `git init` the first time, and commits.
     You review it, create the GitHub repo, and push yourself.

Public versions: your repo stays exactly as you keep it. Where a file needs a different public version (fictional
names in test fixtures, tests that must also run on Linux and macOS), that version lives privately in
`data/publish-overrides/<path>`, and `data/publish-overrides/manifest.json` records the hash of your file it was made
from. The copy uses the public version, and stops if your file has changed since, so you can refresh the public
version before the public copy goes stale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DENY = (".claude/launch.json", ".claude/settings.local.json", "references-private/", "data/")
TEMPLATES = (".env.example",)          # ship these; every other .env* file is a secret
KEY_PATTERNS = {
    "Anthropic key": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "OpenAI-style key": r"\bsk-(?:proj-)?[A-Za-z0-9]{24,}",
    "Google key": r"\bAIza[0-9A-Za-z_\-]{30,}",
    "xAI key": r"\bxai-[A-Za-z0-9]{30,}",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    "Telegram bot token": r"\b\d{8,10}:AA[A-Za-z0-9_\-]{30,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}


OVERRIDES = ROOT / "data" / "publish-overrides"


def overrides() -> dict[str, str]:
    """path → sha256 of the personal file each public version was made from (empty when there are none)."""
    man = OVERRIDES / "manifest.json"
    return json.loads(man.read_text(encoding="utf-8"))["files"] if man.exists() else {}


def source(f: str) -> Path:
    """The file the public copy gets: the public version when one exists, otherwise the file itself."""
    return OVERRIDES / f if f in overrides() and (OVERRIDES / f).is_file() else ROOT / f


def stale_overrides() -> list[str]:
    """Public versions whose personal file changed after they were made (or that are missing)."""
    out = []
    for f, sha in overrides().items():
        if not (OVERRIDES / f).is_file():
            out.append(f"{f}: public version missing in data/publish-overrides/")
        elif (ROOT / f).is_file() and hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != sha:
            out.append(f"{f}: your file changed since its public version was made; update data/publish-overrides/{f} "
                       f"and its hash in manifest.json")
    return out


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def candidates() -> list[str]:
    files = [f for f in git("ls-files").splitlines() if f and (ROOT / f).is_file()]
    def secret_env(f: str) -> bool:      # .env, .env.local, … but never the template a new user copies
        name = f.rsplit("/", 1)[-1]
        return (name == ".env" or name.startswith(".env.")) and name not in TEMPLATES
    return [f for f in files if not secret_env(f) and not any(f == d or f.startswith(d) for d in DENY)]


def markers() -> dict[str, str]:
    """name → literal text that must not appear. Values come from your machine and are never printed."""
    out: dict[str, str] = {}
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, val = line.partition("=")
            val = val.strip().strip('"').strip("'")
            if key and not key.startswith("#") and len(val) >= 8:
                out[f".env value of {key.strip()}"] = val
    try:
        email = git("config", "user.email").strip()
        if email:
            out["your git email"] = email
    except subprocess.CalledProcessError:
        pass
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    if len(user) >= 3:
        for sep in ("/", "\\"):
            out[f"your user folder ({sep})"] = f"Users{sep}{user}{sep}"
        out["your home folder (linux)"] = f"/home/{user}/"
    sys.path.insert(0, str(ROOT / "app" / "src"))
    try:
        from kbos.config import load_settings
        for owner in load_settings().knowledge.github_owners:
            if len(owner) >= 3:
                out[f"github owner '{owner[:2]}…'"] = owner
    except Exception:  # noqa: BLE001 — settings are optional here
        pass
    extra = ROOT / "data" / "publish-markers.txt"
    if extra.exists():
        for i, line in enumerate(extra.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip() and not line.startswith("#"):
                out[f"publish-markers.txt line {i}"] = line.strip()
    return out


def _fake(token: str) -> bool:
    """Test fixtures use obviously fake keys (sk-ant-api03-AAAA…, …abcdefghij…, …SECRET…); real keys look random.  (not-a-secret)"""
    body = re.sub(r"^[a-z]+-(?:ant-)?(?:api\d+-|proj-)?", "", token)
    return len(set(body)) < 10 or "abcdefghij" in body.lower() or "secret" in body.lower() or "zzzz" in body.lower()


def scan(files: list[str]) -> list[str]:
    lits = markers()
    pats = {k: re.compile(v) for k, v in KEY_PATTERNS.items()}
    hits = []
    for f in files:
        try:
            text = source(f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue                       # binary files (images) aren't scanned for text
        low = text.lower()
        for name, val in lits.items():
            if val.lower() in low:
                line = low[:low.index(val.lower())].count("\n") + 1
                hits.append(f"{f}:{line}: {name}")
        for name, pat in pats.items():
            for m in pat.finditer(text):
                if not _fake(m.group(0)):
                    hits.append(f"{f}:{text[:m.start()].count(chr(10)) + 1}: looks like a {name}")
                    break
    return hits


def sync(files: list[str], dest: Path, dry: bool) -> tuple[list[str], list[str]]:
    keep = set(files)
    if (dest / ".git").exists():   # only files the public copy tracks: its gitignored .venv, builds and data stay put
        existing = set(git("ls-files", cwd=dest).splitlines())
    else:
        existing = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()} if dest.exists() else set()
    removed = sorted(existing - keep)
    changed = [f for f in files if not (dest / f).exists() or (dest / f).read_bytes() != source(f).read_bytes()]
    if not dry:
        for f in removed:
            (dest / f).unlink()
        for f in changed:
            (dest / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source(f), dest / f)
    return changed, removed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--to", default=str(ROOT.parent / "KBOS-public"), help="target folder (default: ../KBOS-public)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--message", default="KBOS: sync from development repo")
    a = ap.parse_args()
    dest = Path(a.to).resolve()
    if dest == ROOT or ROOT in dest.parents:
        print("✗ the target must be outside this repo"); return 2

    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("! uncommitted changes in tracked files: the copy uses the working tree as it is now")
    files = candidates()
    print(f"{len(files)} tracked files to publish (after the deny-list)")
    stale = stale_overrides()
    if stale:
        print(f"✗ {len(stale)} public version(s) out of date; nothing was published:")
        for line in stale:
            print("   ", line)
        return 1
    if overrides():
        print(f"✓ {len(overrides())} file(s) published from their public versions (data/publish-overrides/)")
    hits = scan(files)
    if hits:
        print(f"✗ {len(hits)} personal marker(s) found; nothing was published. Fix these (or neutralise them) first:")
        for h in hits:
            print("   ", h)
        return 1
    print("✓ personal-data scan: clean")

    changed, removed = sync(files, dest, a.dry_run)
    print(f"{'would copy' if a.dry_run else 'copied'} {len(changed)} file(s), {'would remove' if a.dry_run else 'removed'} {len(removed)}")
    if a.dry_run:
        return 0
    if not (dest / ".git").exists():
        git("init", "-q", "-b", "main", cwd=dest)
    git("add", "-A", cwd=dest)
    # Executable files (start.sh, scripts) keep their bit: on Windows a copied file is added as 100644, which breaks
    # `./start.sh` on macOS and Linux for anyone who clones the public copy.
    for line in git("ls-files", "-s").splitlines():
        mode, _, _, path = line.split(maxsplit=3)
        if mode == "100755" and path in set(files):
            git("update-index", "--chmod=+x", path, cwd=dest)
    if not git("status", "--porcelain", cwd=dest).strip():
        print("public copy already up to date"); return 0
    first = not subprocess.run(["git", "-c", "safe.directory=*", "rev-parse", "HEAD"], cwd=dest, capture_output=True).returncode == 0
    git("commit", "-q", "-m", "KBOS: initial public release" if first else a.message, cwd=dest)
    print(f"✓ committed in {dest}  ({git('log', '--oneline', '-1', cwd=dest).strip()})")
    print("Next: review it, create an empty GitHub repo, then in that folder: git remote add origin <url> && git push -u origin main")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
