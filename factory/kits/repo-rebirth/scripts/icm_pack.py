#!/usr/bin/env python3
"""
icm_pack.py — zip an ICM workspace for deployment, with privacy defaults.

"Zip the folder, deploy it, and several people can use one model on it."
What goes in: the router, routing, contracts, references, _config, shared,
setup. What stays out unless you ask:
  always   secrets (.env*, keys, credentials), quarantine/ and vault/ (untrusted
           source and sealed archives), tasks/, VCS and build caches
  default  stage output/ folders and product/ (your work product may be private);
           pass --with-outputs to include them

Every packed file is listed with its SHA-256 in manifest.json inside the zip,
and the server refuses a package whose files don't match.

Usage:
    python icm_pack.py <workspace> [--out file.zip] [--with-outputs] [--force]
Exit: 0 packed, 1 the workspace fails its ICM audit (use --force to pack anyway).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icm  # noqa: E402
import icm_audit  # noqa: E402

ALWAYS_OUT = {"quarantine", "vault", "tasks", ".git", "node_modules", "__pycache__", ".venv", "venv", ".next", "dist", "build"}
DEFAULT_OUT = {"output", "product"}
EXAMPLE_CONFIG = {
    "isolation": "per-user",
    "model": {"provider": "auto"},
    "users": [{"id": "owner", "role": "owner", "token_sha256": "<run: icm_serve.py new-token>"}],
    "roles": {"owner": ["read", "write", "run", "approve", "chat", "admin"], "editor": ["read", "write", "run", "chat"],
              "reviewer": ["read", "approve", "chat"], "viewer": ["read"]},
    "stage_permissions": {},
}


def plan(root: Path, with_outputs: bool) -> tuple[list[Path], dict[str, int]]:
    keep, skipped = [], {"secrets": 0, "source_and_sealed": 0, "outputs": 0, "caches": 0}
    for dp, dns, fns in os.walk(root, followlinks=False):
        rel_dir = Path(dp).relative_to(root)
        for d in list(dns):
            if d in ALWAYS_OUT:
                skipped["source_and_sealed" if d in ("quarantine", "vault") else "caches"] += sum(1 for _ in (Path(dp) / d).rglob("*") if _.is_file())
                dns.remove(d)
            elif d in DEFAULT_OUT and not with_outputs:
                n = sum(1 for _ in (Path(dp) / d).rglob("*") if _.is_file())
                skipped["outputs"] += n
                dns.remove(d)
                keep.append(Path(dp) / d / ".keep")           # recreate the empty handoff folder
        for f in fns:
            p = Path(dp) / f
            rel = str(rel_dir / f).replace(os.sep, "/")
            if p.is_symlink():
                continue
            if icm.SECRET_NAMES.search(rel):
                skipped["secrets"] += 1
                continue
            keep.append(p)
    return keep, skipped


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("workspace", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--with-outputs", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    root = a.workspace.resolve()
    if not icm.find_router(root):
        print("Not an ICM workspace: no CLAUDE.md, AGENTS.md or SKILL.md at the root.", file=sys.stderr)
        return 1
    rep = icm_audit.audit(root, {}, template=(root / "SKILL.md").exists() or not (root / "state.json").exists())
    # secrets inside the workspace fail R4, but packing strips them, so they don't block the package (they're reported)
    r4_fails = [f for f in rep["findings"]["R4"] if f["level"] == "fail"]
    if r4_fails and all("secret stored" in f["msg"] for f in r4_fails):
        rep["rules_passed"]["R4"] = True
        for f in r4_fails:
            print(f"note: {f['msg']} It will not be packed.", file=sys.stderr)
    if not all(rep["rules_passed"].values()) and not a.force:
        print(f"The workspace fails its ICM audit ({sum(rep['rules_passed'].values())}/4 rules). "
              f"Fix it or pass --force. Run: icm_audit.py {root}", file=sys.stderr)
        return 1
    files, skipped = plan(root, a.with_outputs)
    out = (a.out or root.parent / f"{root.name}.icm.zip").resolve()
    manifest = {"workspace": root.name, "packed_at": datetime.now(timezone.utc).isoformat(), "with_outputs": a.with_outputs,
                "audit": {"rules_passed": sum(rep["rules_passed"].values()), "stages": len(rep["stages"])},
                "excluded": skipped, "files": {}}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files):
            rel = p.relative_to(root).as_posix()
            data = b"" if p.name == ".keep" and not p.exists() else p.read_bytes()
            z.writestr(zipfile.ZipInfo(rel, date_time=(2020, 1, 1, 0, 0, 0)), data)
            manifest["files"][rel] = icm.sha256_bytes(data)
        z.writestr(zipfile.ZipInfo("manifest.json", date_time=(2020, 1, 1, 0, 0, 0)), json.dumps(manifest, indent=2))
    cfg = out.with_name(out.name.replace(".icm.zip", "") + ".deploy.json")
    if not cfg.exists():
        cfg.write_text(json.dumps(EXAMPLE_CONFIG, indent=2), encoding="utf-8")
    print(f"Packed {len(manifest['files'])} files → {out}", file=sys.stderr)
    print(f"Left out: {skipped['secrets']} secret file(s), {skipped['source_and_sealed']} source/sealed file(s), "
          f"{skipped['outputs']} output file(s){' (use --with-outputs to include)' if skipped['outputs'] else ''}, {skipped['caches']} cache file(s)", file=sys.stderr)
    print(f"Deployment config template: {cfg}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
