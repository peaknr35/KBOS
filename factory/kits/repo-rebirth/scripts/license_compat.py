#!/usr/bin/env python3
"""
license_compat.py v3 — can these dependency licenses ship inside a project
licensed as <target>?

Improvements over v2:
  - SPDX normalisation ("MIT License", "Apache 2.0", "BSD" ...)
  - SPDX expressions: "MIT OR Apache-2.0" passes if ANY option passes;
    "A AND B" needs ALL
  - dev-only dependencies are not distributed, so they never block
  - prints a single machine-readable "Gate:" line for preflight

Conservative matrix for linking a dependency into a distributed project.
It is a triage tool, not legal advice.

Usage:
    python license_compat.py --sbom sbom.json --license MIT --out license-compat.md
Exit: 0 PASS, 1 FAIL (conflicts), 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ALIASES = {
    "mit license": "MIT", "mit": "MIT", "the mit license": "MIT", "expat": "MIT",
    "apache 2.0": "Apache-2.0", "apache-2": "Apache-2.0", "apache license 2.0": "Apache-2.0",
    "apache software license": "Apache-2.0", "apache license, version 2.0": "Apache-2.0", "apache2": "Apache-2.0",
    "bsd": "BSD-3-Clause", "bsd license": "BSD-3-Clause", "new bsd": "BSD-3-Clause", "bsd-3": "BSD-3-Clause",
    "bsd-2": "BSD-2-Clause", "simplified bsd": "BSD-2-Clause", "isc license": "ISC", "isc license (iscl)": "ISC",
    "python software foundation license": "PSF-2.0", "psf": "PSF-2.0",
    "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0", "mpl 2.0": "MPL-2.0",
    "gnu general public license v3 (gplv3)": "GPL-3.0", "gplv3": "GPL-3.0", "gpl-3.0-only": "GPL-3.0", "gpl-3.0-or-later": "GPL-3.0",
    "gnu general public license v2 (gplv2)": "GPL-2.0", "gplv2": "GPL-2.0", "gpl-2.0-only": "GPL-2.0", "gpl-2.0-or-later": "GPL-2.0",
    "gnu lesser general public license v3 (lgplv3)": "LGPL-3.0", "lgpl-3.0-only": "LGPL-3.0", "lgpl-2.1-only": "LGPL-2.1",
    "lgpl-2.1-or-later": "LGPL-2.1", "agpl-3.0-only": "AGPL-3.0", "agpl-3.0-or-later": "AGPL-3.0",
    "the unlicense (unlicense)": "Unlicense", "public domain": "Unlicense", "cc0 1.0": "CC0-1.0",
    "0bsd": "0BSD", "zlib": "Zlib", "blueoak-1.0.0": "BlueOak-1.0.0",
}
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "CC0-1.0", "0BSD",
              "Zlib", "PSF-2.0", "BlueOak-1.0.0", "Python-2.0", "Unicode-DFS-2016", "BSL-1.0", "WTFPL", "CC-BY-4.0"}
WEAK = {"LGPL-2.1", "LGPL-3.0", "MPL-2.0", "EPL-2.0"}
STRONG = {"GPL-2.0", "GPL-3.0"}
NETWORK = {"AGPL-3.0", "SSPL-1.0"}
NONFREE = {"BUSL-1.1", "Elastic-2.0", "Commons-Clause", "proprietary", "UNLICENSED"}


def norm(lic: str) -> str:
    s = lic.strip().strip("()")
    k = s.lower()
    if k in ALIASES:
        return ALIASES[k]
    s = re.sub(r"-(only|or-later)$", "", s)
    return {"LGPL-2.1+": "LGPL-2.1", "GPL-3.0+": "GPL-3.0", "GPL-2.0+": "GPL-2.0"}.get(s, s)


def verdict_single(dep: str, target: str) -> str:
    dep = norm(dep)
    if dep in PERMISSIVE:
        return "ok"
    if dep in NONFREE:
        return "conflict"
    if dep in WEAK:
        return "review"  # usually fine via dynamic linking / unmodified files; needs a look
    if dep in STRONG:
        return "ok" if target in STRONG | NETWORK and (dep == "GPL-3.0" or target == dep) else "conflict"
    if dep in NETWORK:
        return "ok" if target in NETWORK else "conflict"
    return "review"


def verdict_expr(expr: str, target: str) -> str:
    if not expr or expr == "unknown":
        return "review"
    rank = {"ok": 0, "review": 1, "conflict": 2}
    ors = re.split(r"\s+OR\s+|\s*/\s*", expr, flags=re.I)
    best = 2
    for alt in ors:
        ands = re.split(r"\s+AND\s+", alt, flags=re.I)
        worst = max(rank[verdict_single(x, target)] for x in ands)
        best = min(best, worst)
    return {0: "ok", 1: "review", 2: "conflict"}[best]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sbom", type=Path, required=True)
    ap.add_argument("--license", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    try:
        comps = json.loads(a.sbom.read_text(encoding="utf-8")).get("components", [])
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    target = norm(a.license)
    rows = []
    for c in comps:
        lic = c.get("license") or "unknown"
        v = verdict_expr(lic, target)
        dev = c.get("scope") == "optional"
        if dev and v == "conflict":
            v = "review"  # dev tools aren't distributed
        rows.append({"name": c.get("name"), "version": c.get("version"), "license": lic, "verdict": v, "dev": dev})
    conflicts = [r for r in rows if r["verdict"] == "conflict"]
    review = [r for r in rows if r["verdict"] == "review"]
    unknown = [r for r in rows if r["license"] == "unknown"]
    gate = "FAIL" if conflicts else "PASS"
    L = [f"# License Compatibility — target {target}", "", f"## Gate: {gate}", "",
         f"- OK: {len(rows) - len(conflicts) - len(review)}", f"- Review: {len(review)} ({len(unknown)} unknown license)",
         f"- Conflict: {len(conflicts)}", ""]
    if conflicts:
        L += ["## Conflicts (block deploy)", *[f"- {r['name']}@{r['version']} — {r['license']}" for r in conflicts], ""]
    if review:
        L += ["## Needs review", *[f"- {r['name']}@{r['version']} — {r['license']}{' (dev only)' if r['dev'] else ''}" for r in review], ""]
    L.append("Triage only — not legal advice. Unknown licenses: re-run sbom.py with --online, or check the package page.")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("\n".join(L), encoding="utf-8")
    print(f"License gate: {gate} ({len(conflicts)} conflict, {len(review)} review)", file=sys.stderr)
    return 0 if gate == "PASS" else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
