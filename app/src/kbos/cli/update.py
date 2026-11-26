"""`kbos update` (M26): move to a newer KBOS without touching your data, keys or settings, and roll back if needed.

    kbos update --check                  # is there a newer version? what changed? (changes nothing)
    kbos update                          # from this repo's git remote (git pull --ff-only)
    kbos update --from ../KBOS-new       # or a folder / .zip of a newer KBOS
    kbos update --rollback               # put the code (and, if you agree, the database) back as it was

Order, every time: compare versions → back up (code, a patch of your own edits, a copy of the database) → apply →
reinstall + rebuild what changed → `kbos doctor` → print what's new. The PRESERVE set is never read or written.
The same steps for an AI agent doing it by hand: UPDATE-WITH-AI.md at the project root.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from ..paths import CHANGELOG, ROOT, VERSION_FILE
from ..storage.db import DBError, open_file

# Never overwritten, deleted or copied by an update: your library, keys, settings, private references and installs.
PRESERVE = ("data/", "KB OS/", ".env", "factory/config/settings.toml", "references-private/", ".venv/", ".git/",
            "app/web/node_modules/", "app/web/dist/", "graphify-out/", ".claude/")
HEADING = re.compile(r"^##\s+(\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?)\s*(?:[-—:]\s*(.*))?$", re.M)


class UpdateError(RuntimeError):
    pass


# ---------------- versions and the changelog ----------------

def read_version(root: Path = ROOT) -> str:
    f = root / "VERSION"
    return f.read_text(encoding="utf-8").strip() if f.is_file() else "0.0.0"


def vkey(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", v or "0")) or (0,)


def changelog(text: str | None = None, after: str | None = None, upto: str | None = None) -> list[dict]:
    """CHANGELOG.md entries (newest first) with after < version <= upto. Headings look like `## 2026.10.29 — title`."""
    text = CHANGELOG.read_text(encoding="utf-8") if text is None and CHANGELOG.is_file() else (text or "")
    marks = list(HEADING.finditer(text))
    out = []
    for i, m in enumerate(marks):
        v = m.group(1)
        if after and vkey(v) <= vkey(after):
            continue
        if upto and vkey(v) > vkey(upto):
            continue
        body = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip()
        out.append({"version": v, "title": (m.group(2) or "").strip(), "body": body})
    return out


def preserved(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    if rel.startswith(".env") and "/" not in rel:          # every .env* is a secret except the shipped template
        return rel != ".env.example"
    return any(rel.startswith(p) if p.endswith("/") else rel == p for p in PRESERVE)


# ---------------- where the new version comes from ----------------

def _git(root: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode:
        raise UpdateError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def _zip_root(z: zipfile.ZipFile) -> str:
    """The folder inside the zip that holds VERSION ('' when it sits at the top)."""
    for n in z.namelist():
        parts = n.split("/")
        if parts[-1] == "VERSION" and len(parts) <= 2:
            return "/".join(parts[:-1])
    raise UpdateError("that .zip has no VERSION file at its top (or one folder down): not a KBOS release")


def source(root: Path = ROOT, src: str = "") -> dict:
    """{kind: git|folder|zip, version, ...}. src "" = this repo's git remote."""
    if src:
        p = Path(src).expanduser().resolve()
        if p.is_dir():
            if not (p / "VERSION").is_file():
                raise UpdateError(f"{p} has no VERSION file: not a KBOS folder")
            if p == root.resolve():
                raise UpdateError("that's this KBOS folder itself")
            return {"kind": "folder", "path": str(p), "version": read_version(p)}
        if p.suffix.lower() == ".zip" and p.is_file():
            with zipfile.ZipFile(p) as z:
                base = _zip_root(z)
                v = z.read(f"{base}/VERSION" if base else "VERSION").decode("utf-8").strip()
            return {"kind": "zip", "path": str(p), "base": base, "version": v}
        raise UpdateError(f"{src}: not a folder or a .zip")
    if not (root / ".git").exists():
        raise UpdateError("this KBOS isn't a git checkout: pass --from <folder or .zip of a newer KBOS>")
    remotes = _git(root, "remote").split()
    if not remotes:
        raise UpdateError("no git remote to update from: pass --from <folder or .zip of a newer KBOS>")
    remote = "origin" if "origin" in remotes else remotes[0]
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    _git(root, "fetch", "--quiet", remote, branch)
    ref = f"{remote}/{branch}"
    v = _git(root, "show", f"{ref}:VERSION", check=False) or "0.0.0"
    return {"kind": "git", "remote": remote, "branch": branch, "ref": ref, "version": v.strip()}


def check(root: Path = ROOT, src: str = "") -> dict:
    """Compare versions and collect the newer changelog entries. Changes nothing."""
    cur = read_version(root)
    info = source(root, src)
    notes: list[dict] = []
    text = _source_text(root, info, "changelog/CHANGELOG.md") or _source_text(root, info, "CHANGELOG.md")   # new home, then the old one
    if text:
        notes = changelog(text, after=cur, upto=info["version"])
    return {"current": cur, "latest": info["version"], "update_available": vkey(info["version"]) > vkey(cur),
            "source": info, "notes": notes}


def _source_text(root: Path, info: dict, rel: str) -> str:
    try:
        if info["kind"] == "git":
            return _git(root, "show", f"{info['ref']}:{rel}", check=False)
        if info["kind"] == "folder":
            f = Path(info["path"]) / rel
            return f.read_text(encoding="utf-8") if f.is_file() else ""
        with zipfile.ZipFile(info["path"]) as z:
            name = f"{info['base']}/{rel}" if info["base"] else rel
            return z.read(name).decode("utf-8") if name in z.namelist() else ""
    except (OSError, KeyError, UnicodeDecodeError):
        return ""


def _incoming(root: Path, info: dict) -> list[str]:
    """Relative paths the update would write (never anything in PRESERVE)."""
    if info["kind"] == "git":
        names = _git(root, "diff", "--name-only", "HEAD", info["ref"]).splitlines()
    elif info["kind"] == "folder":
        base = Path(info["path"])
        names = [f.relative_to(base).as_posix() for f in base.rglob("*") if f.is_file()]
    else:
        with zipfile.ZipFile(info["path"]) as z:
            pre = f"{info['base']}/" if info["base"] else ""
            names = [n[len(pre):] for n in z.namelist() if n.startswith(pre) and not n.endswith("/")]
    return sorted(n for n in names if n and not preserved(n) and "__pycache__" not in n)


def local_edits(root: Path = ROOT) -> list[str]:
    """Tracked files you changed and haven't committed (they'd be overwritten or block the update)."""
    if not (root / ".git").exists():
        return []
    out = _git(root, "status", "--porcelain", "--untracked-files=no", check=False)
    return [ln[3:].strip().strip('"') for ln in out.splitlines() if ln.strip()]


# ---------------- back up, apply, roll back ----------------

def _updates_dir(settings) -> Path:
    return Path(settings.data_dir) / "updates"


def backup(root: Path, settings, info: dict, files: list[str], stamp: str | None = None) -> dict:
    """Before anything changes: the current copy of every file the update writes, a patch of your uncommitted edits,
    a git tag (git installs), and a copy of the database (when there's room). Returns the manifest."""
    stamp = stamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    d = _updates_dir(settings) / stamp
    (d / "code").mkdir(parents=True, exist_ok=True)
    cur = read_version(root)
    manifest = {"stamp": stamp, "from_version": cur, "to_version": info["version"], "source": info, "files": [],
                "new_files": [], "tag": "", "patch": "", "db_copy": "", "migrations": _migrations(settings)}
    for rel in files:
        f = root / rel
        if f.is_file():
            dest = d / "code" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            manifest["files"].append(rel)
        else:
            manifest["new_files"].append(rel)
    if (root / ".git").exists():
        tag = f"pre-update-{cur}-{stamp}"
        _git(root, "tag", tag, check=False)
        manifest["tag"] = tag
        diff = _git(root, "diff", "HEAD", check=False)
        if diff:
            (d / "my-edits.patch").write_text(diff + "\n", encoding="utf-8")
            manifest["patch"] = str(d / "my-edits.patch")
    db = Path(settings.db_path)
    if db.is_file():
        free = shutil.disk_usage(d).free
        if free > db.stat().st_size * 1.2:
            copy = d / "kbos.sqlite"
            conn = open_file(db, readonly=False)        # an encrypted database's copy stays encrypted (M62)
            try:
                conn.execute("VACUUM INTO ?", (str(copy),))
            finally:
                conn.close()
            manifest["db_copy"] = str(copy)
        else:
            manifest["db_copy_skipped"] = f"not enough free disk for a {db.stat().st_size / 1e9:.1f} GB copy"
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _migrations(settings) -> list[str]:
    db = Path(settings.db_path)
    if not db.is_file():
        return []
    try:
        conn = open_file(db)
        try:
            return [r[0] for r in conn.execute("SELECT name FROM schema_migrations ORDER BY name")]
        finally:
            conn.close()
    except DBError:
        return []


def apply(root: Path, info: dict, files: list[str]) -> None:
    """Write the new version's files. Git: fast-forward only. Folder / zip: copy over, PRESERVE untouched."""
    if info["kind"] == "git":
        _git(root, "merge", "--ff-only", info["ref"])
        return
    if info["kind"] == "folder":
        base = Path(info["path"])
        for rel in files:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(base / rel, dest)
        return
    with zipfile.ZipFile(info["path"]) as z:
        pre = f"{info['base']}/" if info["base"] else ""
        for rel in files:
            dest = root / rel
            if not dest.resolve().is_relative_to(root.resolve()):
                raise UpdateError(f"refusing a zip entry outside the folder: {rel}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(pre + rel))


def rebuild(root: Path, files: list[str], run=subprocess.run) -> list[str]:
    """Reinstall Python when its package changed; rebuild the dashboard when its sources changed. Returns what ran."""
    done = []
    if any(f == "pyproject.toml" or f.startswith("app/src/") for f in files):
        uv = shutil.which("uv")
        cmd = [uv, "pip", "install", "--python", sys.executable, "-e", "."] if uv else \
            [sys.executable, "-m", "pip", "install", "-q", "-e", "."]
        run(cmd, cwd=root, check=True)
        done.append("python package")
    if any(f.startswith("app/web/") for f in files) and (root / "app" / "web" / "package.json").is_file():
        npm = shutil.which("npm") or "npm"
        if any(f in ("app/web/package.json", "app/web/package-lock.json") for f in files):
            run([npm, "ci", "--no-audit", "--no-fund"], cwd=root / "app" / "web", check=True)
            done.append("dashboard packages")
        run([npm, "run", "build"], cwd=root / "app" / "web", check=True)
        done.append("dashboard")
    return done


def latest_backup(settings) -> dict | None:
    d = _updates_dir(settings)
    found = sorted(p for p in d.glob("*/manifest.json")) if d.is_dir() else []
    return json.loads(found[-1].read_text(encoding="utf-8")) if found else None


def rollback(root: Path, settings, restore_db: bool = False) -> dict:
    """Put back the code from the last update's backup (and the database copy, only when you say so)."""
    m = latest_backup(settings)
    if not m:
        raise UpdateError("no update backup found in data/updates/")
    d = _updates_dir(settings) / m["stamp"]
    if m.get("tag") and (root / ".git").exists():
        _git(root, "reset", "--keep", m["tag"])             # --keep refuses to drop your uncommitted edits
    else:
        for rel in m["files"]:
            shutil.copy2(d / "code" / rel, root / rel)
        for rel in m.get("new_files", []):
            (root / rel).unlink(missing_ok=True)
    out = {"to_version": read_version(root), "code": True, "db": False}
    if restore_db and m.get("db_copy") and Path(m["db_copy"]).is_file():
        shutil.copy2(m["db_copy"], settings.db_path)
        for ext in ("-wal", "-shm"):
            Path(str(settings.db_path) + ext).unlink(missing_ok=True)
        out["db"] = True
    return out


# ---------------- the command ----------------

def run_update(a, settings, ask=input, out=print) -> int:
    root = ROOT
    if a.rollback:
        m = latest_backup(settings)
        if not m:
            out("No update backup found (data/updates/).")
            return 1
        migrated = [x for x in _migrations(settings) if x not in m.get("migrations", [])]
        restore_db = False
        if migrated and m.get("db_copy"):
            out(f"The update changed the database ({', '.join(migrated)}). The old code may not read it.")
            restore_db = a.yes or ask(f"Restore the database copy from {m['stamp']}? Anything since is lost. [y/N] ").lower() == "y"
        r = rollback(root, settings, restore_db=restore_db)
        out(f"Rolled back to {r['to_version']}" + (" (database restored)" if r["db"] else "") +
            ". Restart KBOS: kbos up --restart")
        return 0
    try:
        info = check(root, a.source or settings.updates.source)
    except UpdateError as exc:
        out(f"Can't check for an update: {exc}")
        return 1
    out(f"KBOS {info['current']} installed; {info['latest']} available from {info['source']['kind']}"
        f" ({info['source'].get('path') or info['source'].get('ref')}).")
    for n in info["notes"]:
        out(f"\n## {n['version']}{(' — ' + n['title']) if n['title'] else ''}\n{n['body'][:1500]}")
    if a.check:
        out("\n" + ("Run `kbos update` to install it." if info["update_available"] else "You're up to date."))
        return 0
    if not info["update_available"] and not a.yes:
        out("You're up to date (use --yes to reinstall the same version).")
        return 0
    from types import SimpleNamespace

    from ..jobs import busy
    if busy(SimpleNamespace(settings=settings)):          # a sync/import holds the write lock for minutes at a time:
        out("A background job (an import or sync) is writing to the database right now. Wait until it finishes "
            "(Jobs screen), then update: the new version's database changes need the database to themselves.")
        return 1                                          # its migrations couldn't apply and KBOS wouldn't start
    edits = local_edits(root)
    if edits and info["source"]["kind"] == "git":
        out(f"You have uncommitted edits to {len(edits)} tracked file(s): {', '.join(edits[:6])}"
            "\nCommit or stash them first, so the update can't clash with them.")
        return 1
    files = _incoming(root, info["source"])
    if edits and not a.yes:
        clash = sorted(set(edits) & set(files))
        if clash and ask(f"The update overwrites {len(clash)} file(s) you edited ({', '.join(clash[:5])}); your "
                         "versions are saved in the backup. Continue? [y/N] ").lower() != "y":
            return 1
    if not a.yes and ask(f"Update {len(files)} file(s) to {info['latest']}? Your data/, .env and settings.toml are "
                         "never touched; a backup comes first. [y/N] ").lower() != "y":
        return 1
    m = backup(root, settings, info["source"], files)
    out(f"Backed up to data/updates/{m['stamp']}/" + (f" (tag {m['tag']})" if m["tag"] else "") +
        ("" if m["db_copy"] else f" — no database copy: {m.get('db_copy_skipped', 'no database yet')}"))
    try:
        apply(root, info["source"], files)
        built = [] if a.no_build else rebuild(root, files)
    except (UpdateError, subprocess.CalledProcessError, OSError) as exc:
        out(f"The update failed: {exc}\nRoll back with: kbos update --rollback")
        return 1
    out(f"Updated to {read_version(root)}." + (f" Rebuilt: {', '.join(built)}." if built else ""))
    doctor = subprocess.run([sys.executable, "-m", "kbos.cli.main", "doctor"], cwd=root, capture_output=True, text=True)
    tail = [ln for ln in (doctor.stdout or "").splitlines() if ln.strip()][-1:] or ["(no output)"]
    out(f"kbos doctor: {tail[0].strip()}")
    out("Restart KBOS to load it: kbos up --restart   (database changes apply on that start)"
        "\nSomething wrong? kbos update --rollback")
    return 0
