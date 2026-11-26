#!/usr/bin/env python3
"""
verify_diff.py — stage 08 behaviour diff (v2 described this stage but had no tool).

Compares outputs produced by the rebuild against expected outputs, either
captured from the original (inside the Docker sandbox) or written by hand
from SPEC.md. Files are matched by name across the two directories.

Normalisation before comparing: ISO timestamps, epoch times, UUIDs, hex
addresses, temp paths, trailing whitespace; JSON is compared semantically
(key order ignored).

Also prints the exact sandbox command for running the ORIGINAL with
`--emit-docker`, so nobody improvises a less-safe one.

Usage:
    python verify_diff.py --expected <dir> --actual <dir> --out <dir>
    python verify_diff.py --emit-docker --image <img> --inputs <dir> --outputs <dir> [--cmd "..."]
Exit: 0 all match, 1 mismatches.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from difflib import unified_diff
from pathlib import Path

NORMALISERS = [
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<TS>"),
    (re.compile(r"\b1[5-9]\d{8}(?:\d{3})?\b"), "<EPOCH>"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "<UUID>"),
    (re.compile(r"\b0x[0-9a-f]{6,16}\b", re.I), "<ADDR>"),
    (re.compile(r"(?:/tmp|/var/folders|C:\\\\Users\\\\[^\\\\]+\\\\AppData\\\\Local\\\\Temp)[^\s\"']*"), "<TMP>"),
    (re.compile(r"[ \t]+$", re.M), ""),
]


def norm_text(t: str) -> str:
    for rx, rep in NORMALISERS:
        t = rx.sub(rep, t)
    return t.strip()


def norm_json(o):
    if isinstance(o, dict):
        return {k: norm_json(v) for k, v in sorted(o.items())}
    if isinstance(o, list):
        return [norm_json(v) for v in o]
    if isinstance(o, str):
        return norm_text(o)
    return o


def compare(e: Path, a: Path) -> tuple[str, str]:
    et, at = e.read_text(encoding="utf-8", errors="replace"), a.read_text(encoding="utf-8", errors="replace")
    if et == at:
        return "match", "byte-identical"
    try:
        if norm_json(json.loads(et)) == norm_json(json.loads(at)):
            return "match", "JSON-equivalent after normalisation"
    except (json.JSONDecodeError, ValueError):
        pass
    ne, na = norm_text(et), norm_text(at)
    if ne == na:
        return "match", "equal after normalising timestamps/ids/paths"
    diff = "\n".join(list(unified_diff(ne.splitlines(), na.splitlines(), "expected", "actual", lineterm=""))[:40])
    return "mismatch", diff


def docker_cmd(image: str, inputs: Path, outputs: Path, cmd: str | None) -> str:
    parts = ["docker", "run", "--rm",
             "--network", "none",
             "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
             "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--pids-limit", "256", "--memory", "1g", "--cpus", "1",
             "--user", "65534:65534",
             "-v", f"{inputs.resolve()}:/in:ro",
             "-v", f"{outputs.resolve()}:/out:rw",
             image]
    s = " ".join(shlex.quote(p) for p in parts)
    return s + (f" {cmd}" if cmd else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expected", type=Path)
    ap.add_argument("--actual", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--emit-docker", action="store_true")
    ap.add_argument("--image")
    ap.add_argument("--inputs", type=Path)
    ap.add_argument("--outputs", type=Path)
    ap.add_argument("--cmd")
    a = ap.parse_args()

    if a.emit_docker:
        if not (a.image and a.inputs and a.outputs):
            raise SystemExit("--emit-docker needs --image, --inputs, --outputs")
        print(docker_cmd(a.image, a.inputs, a.outputs, a.cmd))
        return 0
    if not (a.expected and a.actual and a.out):
        raise SystemExit("--expected, --actual, --out are required")

    exp = {p.relative_to(a.expected): p for p in a.expected.rglob("*") if p.is_file()}
    act = {p.relative_to(a.actual): p for p in a.actual.rglob("*") if p.is_file()}
    rows = []
    for rel in sorted(set(exp) | set(act), key=str):
        if rel not in act:
            rows.append((str(rel), "missing", "rebuild produced no output for this case"))
        elif rel not in exp:
            rows.append((str(rel), "extra", "no expected output — add one to the spec or ignore"))
        else:
            rows.append((str(rel), *compare(exp[rel], act[rel])))
    m = sum(1 for r in rows if r[1] == "match")
    bad = [r for r in rows if r[1] in ("mismatch", "missing")]
    a.out.mkdir(parents=True, exist_ok=True)
    L = ["# Verify Report", "", f"**Cases**: {len(rows)}  **Match**: {m}  **Mismatch/missing**: {len(bad)}", "",
         "| Case | Result | Note |", "|---|---|---|"]
    for case, res, note in rows:
        L.append(f"| `{case}` | {res} | {note.splitlines()[0][:80] if res != 'mismatch' else 'see diff below'} |")
    for case, res, note in rows:
        if res == "mismatch":
            L += ["", f"### {case}", "```diff", note, "```"]
    (a.out / "verify-report.md").write_text("\n".join(L), encoding="utf-8")
    (a.out / "verify-report.json").write_text(json.dumps(
        [{"case": c, "result": r, "note": n} for c, r, n in rows], indent=2), encoding="utf-8")
    print(f"Verify: {m}/{len(rows)} match, {len(bad)} mismatch/missing", file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
