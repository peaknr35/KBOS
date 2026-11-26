#!/usr/bin/env python3
"""
rebrand_sweep.py — Find leftover references to the original product name.

Exact-match (safe, auto-applyable) and fuzzy-match (needs human review)
scan across code, config, assets, and comments.

Stdlib only.

Usage:
    python rebrand_sweep.py --project <dir> --original-name "<name>" \
        [--original-aliases "alias1,alias2"] --new-name "<name>" \
        [--fuzzy-threshold 0.85] [--apply] --out <output_dir>
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path


TEXT_EXTS = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rs",
             ".go", ".java", ".kt", ".c", ".h", ".cpp", ".hpp", ".rb",
             ".php", ".cs", ".swift", ".sh", ".bash", ".ps1", ".sql",
             ".yml", ".yaml", ".toml", ".json", ".xml", ".ini", ".md",
             ".rst", ".txt", ".cfg", ".conf", ".html", ".css", ".scss",
             ".sass", ".env.example"}

# Files whose job is to name the source (provenance). Never swept.
PROVENANCE_FILES = {"CLEAN_ROOM_CERT.md", "REBIRTH.md", "counsel-brief.md", "ledger.jsonl"}

MANIFEST_FILES = {"package.json", "pyproject.toml", "Cargo.toml",
                  "composer.json", "Gemfile", "project.clj"}


@dataclass
class Finding:
    severity: str        # exact | fuzzy | manifest | url | asset
    file: str
    line: int
    match: str
    context: str
    suggested_replacement: str | None = None


def normalize(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def is_text_file(p: Path) -> bool:
    if p.suffix.lower() in TEXT_EXTS:
        return True
    try:
        with open(p, "rb") as f:
            chunk = f.read(512)
        return b"\x00" not in chunk
    except OSError:
        return False


def sweep_file(p: Path, root: Path, originals: list[str], new_name: str,
               fuzzy_threshold: float) -> list[Finding]:
    findings: list[Finding] = []
    if not is_text_file(p):
        # Check filename for brand hits
        for orig in originals:
            if orig.lower() in p.name.lower():
                findings.append(Finding(
                    severity="asset",
                    file=p.relative_to(root).as_posix(),
                    line=0,
                    match=p.name,
                    context=f"filename contains '{orig}'",
                    suggested_replacement=p.name.lower().replace(orig.lower(), new_name.lower()),
                ))
        return findings

    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings
    lines = text.splitlines()

    rel = p.relative_to(root).as_posix()
    name_norm = [normalize(o) for o in originals]
    new_norm = normalize(new_name)

    for i, line in enumerate(lines, 1):
        low = line.lower()
        # Exact matches (word-boundary, case-insensitive)
        for orig in originals:
            if len(orig) < 3:
                continue
            for m in re.finditer(rf"\b{re.escape(orig)}\b", line, re.IGNORECASE):
                # skip if it's inside CLEAN_ROOM_CERT (provenance is allowed there)
                if "CLEAN_ROOM_CERT" in rel:
                    continue
                findings.append(Finding(
                    severity="exact",
                    file=rel, line=i, match=m.group(0),
                    context=line.strip()[:160],
                    suggested_replacement=new_name if m.group(0).islower() else
                                           new_name.capitalize() if m.group(0)[0].isupper() else new_name,
                ))

        # URL/domain leftovers
        for m in re.finditer(r"https?://([a-z0-9.-]+)(/[^\s'\"]*)?", line, re.IGNORECASE):
            host = m.group(1)
            for orig in originals:
                if orig.lower().replace(" ", "") in host.lower() and orig.lower() != new_name.lower():
                    findings.append(Finding(
                        severity="url", file=rel, line=i, match=m.group(0),
                        context=line.strip()[:160],
                        suggested_replacement=None,
                    ))
                    break

        # Fuzzy — only on tokens with length comparable to original
        for orig, orig_norm in zip(originals, name_norm):
            if len(orig_norm) < 4:
                continue
            for tok in re.findall(r"[A-Za-z][A-Za-z0-9_-]{3,}", line):
                tok_norm = normalize(tok)
                if tok_norm == orig_norm or tok_norm == new_norm:
                    continue
                if abs(len(tok_norm) - len(orig_norm)) > 2:
                    continue
                ratio = difflib.SequenceMatcher(None, tok_norm, orig_norm).ratio()
                if ratio >= fuzzy_threshold:
                    findings.append(Finding(
                        severity="fuzzy", file=rel, line=i, match=tok,
                        context=line.strip()[:160],
                        suggested_replacement=None,  # never auto-apply fuzzy
                    ))

    # Manifest fields — add a special severity
    if p.name in MANIFEST_FILES:
        try:
            if p.name == "package.json":
                data = json.loads(text)
                for field in ("name", "author", "homepage", "repository", "bugs"):
                    val = str(data.get(field, ""))
                    for orig in originals:
                        if orig.lower() in val.lower():
                            findings.append(Finding(
                                severity="manifest", file=rel, line=0,
                                match=f"{field}: {val[:80]}",
                                context=f"package.json {field} contains original name",
                            ))
                            break
        except Exception:
            pass
    return findings


def auto_apply_exact(findings: list[Finding], project: Path) -> list[Finding]:
    applied = []
    # group by file
    by_file: dict[str, list[Finding]] = {}
    for f in findings:
        if f.severity == "exact" and f.suggested_replacement:
            by_file.setdefault(f.file, []).append(f)

    for rel, group in by_file.items():
        p = project / rel
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        for f in group:
            # Replace case-preserving; but we already captured match text
            text = re.sub(rf"\b{re.escape(f.match)}\b", f.suggested_replacement, text)
            applied.append(f)
        try:
            p.write_text(text, encoding="utf-8")
        except OSError:
            pass
    return applied


def write_outputs(out: Path, findings: list[Finding], applied: list[Finding]) -> None:
    out.mkdir(parents=True, exist_ok=True)

    with (out / "sweep-findings.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["severity", "file", "line", "match", "context", "suggested_replacement"])
        for fd in findings:
            w.writerow([fd.severity, fd.file, fd.line, fd.match,
                        fd.context, fd.suggested_replacement or ""])

    if applied:
        lines = ["# Sweep — Auto-Applied Replacements", ""]
        for fd in applied:
            lines.append(f"- `{fd.file}:{fd.line}` — `{fd.match}` → `{fd.suggested_replacement}`")
        (out / "sweep-applied.md").write_text("\n".join(lines), encoding="utf-8")
    else:
        (out / "sweep-applied.md").write_text("# No auto-applied replacements\n", encoding="utf-8")

    fuzzy = [fd for fd in findings if fd.severity == "fuzzy"]
    manifest = [fd for fd in findings if fd.severity == "manifest"]
    url = [fd for fd in findings if fd.severity == "url"]
    asset = [fd for fd in findings if fd.severity == "asset"]
    manual = fuzzy + manifest + url + asset

    if manual:
        lines = ["# Sweep — Needs Human Review", "",
                 "These findings require judgment. Review each and update manually.", ""]
        if manifest:
            lines.append("## Manifest fields")
            for fd in manifest:
                lines.append(f"- `{fd.file}` — {fd.match}")
            lines.append("")
        if url:
            lines.append("## URLs / domains")
            for fd in url:
                lines.append(f"- `{fd.file}:{fd.line}` — `{fd.match}`")
            lines.append("")
        if asset:
            lines.append("## Asset filenames")
            for fd in asset:
                lines.append(f"- `{fd.file}` — rename to `{fd.suggested_replacement}`")
            lines.append("")
        if fuzzy:
            lines.append("## Fuzzy matches (edit distance)")
            for fd in fuzzy:
                lines.append(f"- `{fd.file}:{fd.line}` — `{fd.match}` — context: _{fd.context}_")
        (out / "sweep-manual.md").write_text("\n".join(lines), encoding="utf-8")
    else:
        (out / "sweep-manual.md").write_text("# No manual-review findings\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--original-name", required=True)
    p.add_argument("--original-aliases", default="")
    p.add_argument("--new-name", required=True)
    p.add_argument("--fuzzy-threshold", type=float, default=0.85)
    p.add_argument("--apply", action="store_true", help="Auto-apply safe exact-match replacements")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    originals = [args.original_name] + [s.strip() for s in args.original_aliases.split(",") if s.strip()]

    all_findings: list[Finding] = []
    for fp in args.project.rglob("*"):
        if not fp.is_file():
            continue
        if any(s in fp.parts for s in {".git", "node_modules", "dist", "build", "target", "__pycache__", ".next"}):
            continue
        if fp.name in PROVENANCE_FILES:
            continue
        all_findings.extend(sweep_file(fp, args.project, originals, args.new_name, args.fuzzy_threshold))

    applied = []
    if args.apply:
        applied = auto_apply_exact(all_findings, args.project)
        # Re-run to pick up remaining fuzzy/manual
        remaining: list[Finding] = []
        for fp in args.project.rglob("*"):
            if not fp.is_file():
                continue
            if any(s in fp.parts for s in {".git", "node_modules", "dist", "build", "target", "__pycache__", ".next"}):
                continue
            if fp.name in PROVENANCE_FILES:
                continue
            remaining.extend(sweep_file(fp, args.project, originals, args.new_name, args.fuzzy_threshold))
        all_findings = remaining

    write_outputs(args.out, all_findings, applied)
    counts = {"exact": 0, "fuzzy": 0, "manifest": 0, "url": 0, "asset": 0}
    for f in all_findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    print(f"Sweep: {counts}; auto-applied {len(applied)}", file=sys.stderr)
    # Exit non-zero if there are remaining findings
    return 0 if sum(counts.values()) == 0 else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
