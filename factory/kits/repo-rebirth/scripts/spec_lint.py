#!/usr/bin/env python3
"""
spec_lint.py — gate between stage 04 (understand) and stage 07 (rebuild).

The spec is the ONLY thing the rebuild may read, so it must not smuggle
source code or source text across the clean-room wall. Checks:

  structure   ARCHITECTURE.md, SPEC.md, DEPENDENCIES.md, PROMPTS.md exist
              with their required sections; every SPEC.md interface is
              tagged [must]/[should]/[could] (parity scoring needs it)
  no-code     fenced code blocks (other than plain text / diagrams) and
              code-shaped lines (def/function/class/import/=>/braces)
  no-copying  8-word shingles shared with source comments/docs/strings
              (only when --source is given; reads sealed archives too)

On PASS it can freeze the spec: hashes the four files and logs a
`spec-frozen` event in the ledger. Stage 07 must use exactly that spec.

Usage:
    python spec_lint.py --spec <dir> [--source <dir|sealed.tar.gz>]
        [--ledger ledger.jsonl --freeze] --out <dir>
Exit: 0 PASS, 1 FAIL.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_detect  # noqa: E402
import ledger  # noqa: E402

REQUIRED = {
    "ARCHITECTURE.md": ["summary", "entry points", "module", "data flow"],
    "SPEC.md": [],
    "DEPENDENCIES.md": ["keep", "swap", "drop"],
    "PROMPTS.md": ["module"],
}
ALLOWED_FENCES = {"", "text", "txt", "mermaid", "ascii", "diagram", "plaintext"}
CODE_LINE = re.compile(
    r"^\s*(?:def |async def |class \w+[(:]|function\s+\w+\s*\(|import \w|from [\w.]+ import |"
    r"(?:const|let|var)\s+\w+\s*=|public |private |fn \w+\s*\(|#include|package \w|return\s|"
    r"\w+\s*=>\s*[{(]|if\s*\(.+\)\s*\{|for\s*\(.+;.+;|\}\s*else\s*\{|SELECT .+ FROM |INSERT INTO )")
SHINGLE = 8


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def shingles(text: str) -> set[str]:
    w = words(text)
    return {" ".join(w[i:i + SHINGLE]) for i in range(len(w) - SHINGLE + 1)}


def source_prose(src: Path) -> set[str]:
    """Shingles from comments, docstrings and string literals in source code + README text."""
    out: set[str] = set()
    for rel, data in copy_detect.iter_files(src):
        ext = Path(rel).suffix.lower()
        text = data.decode("utf-8", errors="replace")
        if ext in (".md", ".rst", ".txt"):
            out |= shingles(text)
        elif ext in copy_detect.CODE_EXT:
            pieces = re.findall(r"#[^\n]*|//[^\n]*|/\*.*?\*/|\"\"\".*?\"\"\"|'''.*?'''|\"[^\"\n]{30,}\"|'[^'\n]{30,}'", text, re.S)
            out |= shingles(" \n ".join(pieces))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", type=Path, required=True)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--max-shared-shingles", type=int, default=3,
                    help="Shared 8-word phrases tolerated (common phrasing collides occasionally)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    errors: list[str] = []
    warns: list[str] = []
    texts: dict[str, str] = {}
    for fn, sections in REQUIRED.items():
        p = a.spec / fn
        if not p.exists():
            errors.append(f"{fn} missing")
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        texts[fn] = t
        low = t.lower()
        for s in sections:
            if s not in low:
                errors.append(f"{fn}: required section mentioning '{s}' not found")

    spec = texts.get("SPEC.md", "")
    ifaces = re.findall(r"^##\s+(.+)$", spec, re.M)
    if not ifaces and "SPEC.md" in texts:
        errors.append("SPEC.md: no '## <interface>' blocks found")
    untagged = [h for h in ifaces if not re.search(r"\[(must|should|could)\]", h, re.I)]
    if untagged:
        errors.append(f"SPEC.md: {len(untagged)} interface(s) lack a [must]/[should]/[could] tag, e.g. '{untagged[0][:60]}'")
    for h in ifaces:
        if not re.search(r"\[(S|M|L|XL)\]", h):
            warns.append(f"SPEC.md: '{h[:50]}' has no effort tag [S]/[M]/[L]/[XL] — parity scoring will assume M")
            break

    code_hits: list[str] = []
    for fn, t in texts.items():
        for m in re.finditer(r"^```([\w+-]*)\s*$(.*?)^```", t, re.M | re.S):
            lang = m.group(1).lower()
            if lang not in ALLOWED_FENCES:
                code_hits.append(f"{fn}: fenced block tagged '{lang}'")
            else:
                body_lines = m.group(2).splitlines()
                n = sum(1 for l in body_lines if CODE_LINE.match(l))
                if n >= 2:
                    code_hits.append(f"{fn}: fenced block contains {n} code-shaped lines")
        prose = re.sub(r"^```.*?^```", "", t, flags=re.M | re.S)
        for i, line in enumerate(prose.splitlines(), 1):
            if CODE_LINE.match(line):
                code_hits.append(f"{fn}:{i}: code-shaped line: `{line.strip()[:70]}`")
    if code_hits:
        errors.append(f"{len(code_hits)} code fragment(s) in spec — describe behaviour, not implementation")

    shared: list[str] = []
    if a.source:
        src_sh = source_prose(a.source)
        spec_sh = set().union(*(shingles(t) for t in texts.values())) if texts else set()
        shared = sorted(spec_sh & src_sh)
        if len(shared) > a.max_shared_shingles:
            errors.append(f"{len(shared)} eight-word phrases copied from source comments/docs/strings — paraphrase them")
    else:
        warns.append("--source not given: copied-prose check skipped")

    verdict = "PASS" if not errors else "FAIL"
    a.out.mkdir(parents=True, exist_ok=True)
    L = ["# Spec Lint", "", f"## Verdict: {verdict}", "", f"- Interfaces: {len(ifaces)}", ""]
    if errors:
        L += ["## Errors", *[f"- {e}" for e in errors], ""]
    if code_hits:
        L += ["## Code fragments", *[f"- {c}" for c in code_hits[:50]], ""]
    if shared:
        L += ["## Phrases shared with source", *[f"- \"{s}\"" for s in shared[:30]], ""]
    if warns:
        L += ["## Warnings", *[f"- {w}" for w in warns]]

    if verdict == "PASS" and a.freeze:
        if not a.ledger:
            raise SystemExit("--freeze requires --ledger")
        h = ledger.spec_hash(a.spec)
        ledger.append(a.ledger, "spec-frozen", {"spec_dir": str(a.spec.resolve()), "spec_sha256": h,
                                                "interfaces": len(ifaces)})
        L += ["", f"## Frozen", f"Spec SHA-256 `{h}` recorded in the ledger."]
    (a.out / "spec-lint.md").write_text("\n".join(L), encoding="utf-8")
    print(f"Spec lint: {verdict} ({len(errors)} errors, {len(code_hits)} code fragments, {len(shared)} copied phrases)", file=sys.stderr)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
