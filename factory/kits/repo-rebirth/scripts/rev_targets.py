#!/usr/bin/env python3
"""
rev_targets.py — work out what a target is, and get a safe, read-only copy to analyse.

Targets: a folder (source, extracted JS/Electron app, installed app), an .asar,
an app install (finds resources/app.asar or Contents/Resources/app.asar), a native
binary (ELF/PE/Mach-O), an archive (.zip .apk .ipa .tar.gz .tgz .crx .xpi), a
GitHub repo (owner/repo or URL, fetched through the API, never cloned), or a
website URL.

Extracted copies are cached by content hash under $RRS_HOME/cache/targets/ so
reruns are fast and history can point at the exact bytes that were analysed.
Nothing is ever executed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rev_asar  # noqa: E402
import rev_native  # noqa: E402

HERE = Path(__file__).resolve().parent
ARCHIVE_EXT = (".zip", ".apk", ".ipa", ".aab", ".crx", ".xpi", ".jar", ".tar.gz", ".tgz", ".tar")
GH_RX = re.compile(r"^(?:https?://github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")
MAX_UNPACK = 2 * 1024 ** 3


def rrs_home() -> Path:
    return Path(os.environ.get("RRS_HOME", Path.home() / "repo-rebirth-workspace")).expanduser()


def cache_root() -> Path:
    p = rrs_home() / "cache" / "targets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root: Path, limit: int = 50_000) -> str:
    h = hashlib.sha256()
    n = 0
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink() and ".git" not in p.parts:
            st = p.stat()
            h.update(f"{p.relative_to(root).as_posix()}\0{st.st_size}\0".encode())
            if st.st_size < 8 * 2**20:
                h.update(hashlib.sha256(p.read_bytes()).digest())
            n += 1
            if n >= limit:
                break
    return h.hexdigest()


def find_app_asar(d: Path) -> Path | None:
    for rel in ("resources/app.asar", "Contents/Resources/app.asar", "app.asar"):
        if (d / rel).is_file():
            return d / rel
    for p in d.glob("**/app.asar"):
        if len(p.relative_to(d).parts) <= 5:
            return p
    return None


def identify(target: str) -> dict:
    """Classify without copying or running anything."""
    t = target.strip()
    if re.match(r"^https?://", t) and "github.com/" not in t:
        return {"kind": "web", "target": t, "label": re.sub(r"^https?://", "", t).split("/")[0]}
    m = GH_RX.match(t)
    if m and not Path(t).exists():
        return {"kind": "github", "target": t, "owner": m.group(1), "repo": m.group(2), "label": f"{m.group(1)}/{m.group(2)}"}
    p = Path(t).expanduser()
    if not p.exists():
        return {"kind": "missing", "target": t, "label": t}
    p = p.resolve()
    if p.is_dir():
        asar = find_app_asar(p)
        if asar and not (p / "package.json").exists():
            return {"kind": "electron-install", "target": str(p), "asar": str(asar), "label": p.name}
        if (p / "package.json").exists():
            try:
                pj = json.loads((p / "package.json").read_text("utf-8", "replace"))
                deps = {**pj.get("dependencies", {}), **pj.get("devDependencies", {})}
                kind = "electron-app" if "electron" in deps or (p / "preload.js").exists() else "js-app"
                return {"kind": kind, "target": str(p), "label": pj.get("productName") or pj.get("name") or p.name}
            except Exception:  # noqa: BLE001
                pass
        return {"kind": "source", "target": str(p), "label": p.name}
    if p.suffix == ".asar" or rev_asar.is_asar(p):
        return {"kind": "asar", "target": str(p), "label": p.parent.parent.name if p.parent.name == "resources" else p.stem}
    if rev_native.is_native(p):
        return {"kind": "native", "target": str(p), "label": p.name}
    name = p.name.lower()
    if any(name.endswith(e) for e in ARCHIVE_EXT) or zipfile.is_zipfile(p):
        return {"kind": "archive", "target": str(p), "label": p.name}
    if p.suffix.lower() in (".js", ".mjs", ".cjs", ".ts", ".html", ".py"):
        return {"kind": "file", "target": str(p), "label": p.name}
    return {"kind": "unknown-file", "target": str(p), "label": p.name}


def _safe_zip_extract(zp: Path, dest: Path) -> dict:
    total, n, refused = 0, 0, []
    with zipfile.ZipFile(zp) as z:
        for info in z.infolist():
            name = info.filename
            if name.endswith("/"):
                continue
            out = (dest / name).resolve()
            if not str(out).startswith(str(dest.resolve())) or name.startswith("/") or ".." in Path(name).parts:
                refused.append(name)
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                refused.append(name + " (symlink)")
                continue
            total += info.file_size
            n += 1
            if total > MAX_UNPACK or n > 200_000:
                raise ValueError("archive is larger than the extraction cap")
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
    return {"files": n, "bytes": total, "refused": refused}


def _safe_tar_extract(tp: Path, dest: Path) -> dict:
    with tarfile.open(tp) as t:
        members = [m for m in t.getmembers() if m.isfile() or m.isdir()]
        if sum(m.size for m in members) > MAX_UNPACK:
            raise ValueError("archive is larger than the extraction cap")
        if hasattr(tarfile, "data_filter"):
            t.extractall(dest, members=members, filter="data")
        else:
            for m in members:
                if m.name.startswith("/") or ".." in Path(m.name).parts:
                    continue
                t.extract(m, dest)
    return {"files": sum(1 for m in members if m.isfile())}


def _readonly(d: Path) -> None:
    for p in d.rglob("*"):
        try:
            if p.is_file():
                p.chmod(0o444)
        except OSError:
            pass


def materialize(ident: dict, log=print) -> dict:
    """Return {"root": Path or None, "file": Path or None, "digest", "notes": [...]}.
    Folders are analysed in place (read-only). Archives, ASARs and repos are extracted
    once into the cache, keyed by content hash."""
    kind = ident["kind"]
    notes: list[str] = []
    if kind in ("source", "js-app", "electron-app"):
        root = Path(ident["target"])
        return {"root": root, "file": None, "digest": tree_digest(root), "notes": ["analysed in place; nothing was copied or modified"]}
    if kind == "file":
        p = Path(ident["target"])
        return {"root": p.parent, "file": p, "digest": sha256_file(p), "notes": [], "only": [p.name]}
    if kind == "native":
        p = Path(ident["target"])
        return {"root": None, "file": p, "digest": sha256_file(p), "notes": []}
    if kind in ("asar", "electron-install"):
        asar = Path(ident.get("asar") or ident["target"])
        digest = sha256_file(asar)
        dest = cache_root() / f"asar-{digest[:16]}"
        if not dest.exists():
            tmp = dest.with_name(dest.name + ".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            info = rev_asar.extract(asar, tmp)
            (tmp / ".rrs-extract.json").write_text(json.dumps({"source": str(asar), "sha256": digest, **info}, indent=2), encoding="utf-8")
            _readonly(tmp)
            tmp.rename(dest)
        info = json.loads((dest / ".rrs-extract.json").read_text(encoding="utf-8"))
        if info.get("integrity_mismatch"):
            notes.append(f"{len(info['integrity_mismatch'])} file(s) don't match the archive's own integrity hashes")
        if info.get("unpacked_missing"):
            notes.append(f"{len(info['unpacked_missing'])} unpacked file(s) were not found beside the archive")
        notes.append(f"extracted {info['files']} files from {asar.name} into the read-only cache")
        if kind == "electron-install":
            others = [p.relative_to(ident["target"]).as_posix() for p in Path(ident["target"]).glob("*")
                      if p.is_file() and rev_native.is_native(p)][:10]
            if others:
                notes.append("native executables beside the app (analyse separately if needed): " + ", ".join(others))
        return {"root": dest, "file": asar, "digest": digest, "notes": notes}
    if kind == "archive":
        p = Path(ident["target"])
        digest = sha256_file(p)
        dest = cache_root() / f"archive-{digest[:16]}"
        if not dest.exists():
            tmp = dest.with_name(dest.name + ".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            info = _safe_zip_extract(p, tmp) if zipfile.is_zipfile(p) else _safe_tar_extract(p, tmp)
            (tmp / ".rrs-extract.json").write_text(json.dumps({"source": str(p), "sha256": digest, **info}, indent=2), encoding="utf-8")
            _readonly(tmp)
            tmp.rename(dest)
        inner = find_app_asar(dest)
        if inner:
            notes.append(f"the archive contains an Electron app ({inner.relative_to(dest).as_posix()})")
            sub = materialize({"kind": "asar", "target": str(inner)}, log)
            sub["notes"] = notes + sub["notes"]
            return sub
        if p.suffix.lower() in (".apk", ".aab") or (dest / "classes.dex").exists():
            notes.append("Android package: the manifest and resources are read; compiled Dalvik code (classes*.dex) "
                         "needs the JADX provider to decompile (see rrs.py doctor)")
        return {"root": dest, "file": p, "digest": digest, "notes": notes}
    if kind == "github":
        slug = f"{ident['owner']}/{ident['repo']}"
        dest = cache_root() / f"github-{ident['owner']}-{ident['repo']}"
        if not dest.exists():
            tmp = dest.with_name(dest.name + ".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            r = subprocess.run([sys.executable, "-I", str(HERE / "fetch_repo.py"), slug, "--out", str(tmp)],
                               capture_output=True, text=True, timeout=600, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                raise RuntimeError(f"could not fetch {slug} through the GitHub API: {r.stderr.strip()[-400:]}")
            tmp.rename(dest)
        subdirs = [d for d in dest.iterdir() if d.is_dir()]
        root = subdirs[0] if len(subdirs) == 1 else dest
        notes.append(f"fetched {slug} through the GitHub API into the read-only cache (never cloned)")
        return {"root": root, "file": None, "digest": tree_digest(root), "notes": notes}
    if kind == "web":
        return {"root": None, "file": None, "digest": hashlib.sha256(ident["target"].encode()).hexdigest(), "notes": []}
    raise ValueError(f"can't analyse this target ({kind}): {ident['target']}")


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    i = identify(sys.argv[1])
    print(json.dumps(i, indent=2))
