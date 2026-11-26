#!/usr/bin/env python3
"""
sbom.py v3 — software bill of materials for the rebuild, WITH licenses.

v2 bug: components had no license field, so license_compat.py marked every
dependency "unknown" and the license gate checked nothing.

License resolution order:
  1. installed metadata on disk — node_modules/<pkg>/package.json,
     .venv/**/site-packages/*.dist-info/METADATA, Cargo registry sources
  2. --online: npm registry, PyPI JSON API, crates.io API (your OWN deps;
     network is fine here — it's not the untrusted source)
  3. otherwise "unknown" (never guessed)

Usage:
    python sbom.py <project_dir> --out sbom.json [--online]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SKIP = {"node_modules", "target", "dist", "build", ".git", ".venv", "venv", "__pycache__", ".next"}


def manifests(project: Path) -> list[dict]:
    deps: list[dict] = []
    for dp, dns, fns in os.walk(project):
        dns[:] = [d for d in dns if d not in SKIP]
        for fn in fns:
            p = Path(dp) / fn
            try:
                t = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if fn == "package.json":
                try:
                    d = json.loads(t)
                except json.JSONDecodeError:
                    continue
                for sec in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                    for k, v in (d.get(sec) or {}).items():
                        deps.append({"eco": "npm", "name": k, "version": re.sub(r"^[\^~>=<\s]+", "", str(v)), "scope": "dev" if sec == "devDependencies" else "runtime"})
            elif re.match(r"requirements.*\.txt$", fn):
                for line in t.splitlines():
                    line = line.split("#")[0].strip()
                    m = re.match(r"([A-Za-z0-9_.\-]+)\s*(?:[=<>!~]=?\s*([\w.]+))?", line)
                    if m and not line.startswith("-"):
                        deps.append({"eco": "pypi", "name": m.group(1), "version": m.group(2) or "", "scope": "dev" if "dev" in fn else "runtime"})
            elif fn == "pyproject.toml":
                for blk_name, scope in (("dependencies", "runtime"),):
                    blk = re.search(rf"^{blk_name}\s*=\s*\[(.*?)\]", t, re.S | re.M)
                    if blk:
                        for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)\s*(?:[=<>!~]=?\s*([\w.]+))?", blk.group(1)):
                            deps.append({"eco": "pypi", "name": m.group(1), "version": m.group(2) or "", "scope": scope})
            elif fn == "Cargo.toml":
                for sec in re.finditer(r"^\[((?:dev-|build-)?dependencies)\]\s*\n(.*?)(?=^\[|\Z)", t, re.S | re.M):
                    for m in re.finditer(r"^([\w-]+)\s*=\s*(?:\"([^\"]+)\"|\{[^}]*version\s*=\s*\"([^\"]+)\")", sec.group(2), re.M):
                        deps.append({"eco": "cargo", "name": m.group(1), "version": m.group(2) or m.group(3) or "", "scope": "dev" if "dev" in sec.group(1) else "runtime"})
    seen, out = set(), []
    for d in deps:
        k = (d["eco"], d["name"].lower())
        if k not in seen:
            seen.add(k)
            out.append(d)
    return out


def local_license(project: Path, d: dict) -> str | None:
    if d["eco"] == "npm":
        p = project / "node_modules" / d["name"] / "package.json"
        if p.exists():
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
                lic = j.get("license")
                if isinstance(lic, dict):
                    lic = lic.get("type")
                if not lic and isinstance(j.get("licenses"), list) and j["licenses"]:
                    lic = " OR ".join(x.get("type", "") for x in j["licenses"] if isinstance(x, dict))
                return lic or None
            except Exception:
                return None
    if d["eco"] == "pypi":
        norm = re.sub(r"[-_.]+", "_", d["name"]).lower()
        for venv in (".venv", "venv", "env"):
            for meta in (project / venv).glob("lib*/python*/site-packages/*.dist-info/METADATA"):
                if meta.parent.name.lower().startswith(norm + "-"):
                    t = meta.read_text(encoding="utf-8", errors="replace")
                    m = re.search(r"^License-Expression:\s*(.+)$", t, re.M) or re.search(r"^License:\s*(.{1,80})$", t, re.M)
                    if m and m.group(1).strip() not in ("UNKNOWN", ""):
                        return m.group(1).strip()
                    c = re.findall(r"^Classifier:\s*License :: OSI Approved :: (.+)$", t, re.M)
                    if c:
                        return " OR ".join(c)
    if d["eco"] == "cargo":
        reg = Path.home() / ".cargo" / "registry" / "src"
        for p in reg.glob(f"*/{d['name']}-*/Cargo.toml"):
            m = re.search(r"^license\s*=\s*\"([^\"]+)\"", p.read_text(encoding="utf-8", errors="replace"), re.M)
            if m:
                return m.group(1)
    return None


def online_license(d: dict) -> str | None:
    try:
        if d["eco"] == "npm":
            url = f"https://registry.npmjs.org/{d['name'].replace('/', '%2F')}/latest"
            j = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "rrs-sbom/3"}), timeout=20).read())
            lic = j.get("license")
            return lic.get("type") if isinstance(lic, dict) else lic
        if d["eco"] == "pypi":
            j = json.loads(urllib.request.urlopen(f"https://pypi.org/pypi/{d['name']}/json", timeout=20).read())
            info = j.get("info", {})
            if info.get("license_expression"):
                return info["license_expression"]
            c = [x.split(" :: ")[-1] for x in info.get("classifiers", []) if x.startswith("License :: OSI Approved")]
            return " OR ".join(c) if c else (info.get("license") or None)[:80] if info.get("license") else None
        if d["eco"] == "cargo":
            req = urllib.request.Request(f"https://crates.io/api/v1/crates/{d['name']}", headers={"User-Agent": "rrs-sbom/3 (license lookup)"})
            j = json.loads(urllib.request.urlopen(req, timeout=20).read())
            vs = j.get("versions") or []
            return vs[0].get("license") if vs else None
    except Exception:
        return None
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("project", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--online", action="store_true")
    a = ap.parse_args()
    deps = manifests(a.project)
    for d in deps:
        lic, src = local_license(a.project, d), "installed-metadata"
        if not lic and a.online:
            lic, src = online_license(d), "registry"
        d["license"] = lic or "unknown"
        d["license_source"] = src if lic else "none"
    purl_type = {"npm": "npm", "pypi": "pypi", "cargo": "cargo"}
    sbom = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "metadata": {"timestamp": datetime.now(timezone.utc).isoformat(),
                     "tools": [{"name": "repo-rebirth-sbom", "version": "3.0"}],
                     "component": {"type": "application", "name": a.project.name}},
        "components": [{
            "type": "library", "name": d["name"], "version": d["version"] or "unspecified",
            "scope": "optional" if d["scope"] == "dev" else "required",
            "purl": f"pkg:{purl_type[d['eco']]}/{d['name']}" + (f"@{d['version']}" if d["version"] else ""),
            "licenses": [{"expression": d["license"]}] if d["license"] != "unknown" else [],
            "license": d["license"], "license_source": d["license_source"], "ecosystem": d["eco"],
        } for d in deps],
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(sbom, indent=2), encoding="utf-8")
    unknown = sum(1 for d in deps if d["license"] == "unknown")
    print(f"SBOM: {len(deps)} components, {unknown} with unknown license" + ("" if a.online else " (try --online)"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
