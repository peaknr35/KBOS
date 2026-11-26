#!/usr/bin/env python3
"""
copy_detect.py — measure how much of the rebuild was copied from the source.

Turns "I didn't copy anything" into a number. Four checks:

  1. Code fingerprints (winnowing, the algorithm behind Stanford's MOSS).
     Two normalisations:
       literal     — comments/whitespace stripped, identifiers kept.
                     High overlap here = copy-paste. This is the gate.
       structural  — identifiers/numbers/strings abstracted. High overlap
                     here = copied-then-renamed. Reported for review.
  2. Identical files after normalisation.
  3. String literals >= 24 chars (UI copy, error messages, docs text)
     appearing verbatim in the rebuild — the copyright-relevant kind.
  4. Binary assets (images, fonts, icons) with identical SHA-256; plus a
     perceptual hash for images when Pillow is installed (optional).

Reads the source either from a directory or directly from a
`.sealed.tar.gz` made by ledger.py — no unsealing required.

Usage:
    python copy_detect.py --source <dir|sealed.tar.gz> --rebuild <dir> --out <dir>
        [--fail-at 0.30] [--review-at 0.12]

Exit: 0 PASS, 1 REVIEW, 2 FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rs", ".go", ".java", ".kt",
            ".c", ".cc", ".cpp", ".h", ".hpp", ".rb", ".php", ".cs", ".swift", ".vue", ".svelte",
            ".css", ".scss", ".html", ".sql", ".sh", ".lua", ".dart"}
ASSET_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".woff", ".woff2",
             ".ttf", ".otf", ".mp3", ".wav", ".mp4", ".webm", ".pdf"}
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", "__pycache__", ".next", ".venv", "venv", "vendor"}
K = 10      # tokens per k-gram
W = 6       # winnowing window
MIN_LIT = 24

KEYWORDS = set("""
abstract and as assert async await break case catch class const continue def default del delete do elif
else enum except export extends false final finally fn for from func function global go if impl import in
instanceof interface is lambda let loop match mod mut new nil none not null or package pass private
protected pub public raise return self static struct super switch this throw throws true try type typeof
use var void where while with yield
""".split())

TOKEN = re.compile(r"""
    (?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)
  | (?P<num>\b\d[\d_.xXa-fA-F]*\b)
  | (?P<id>[A-Za-z_$][\w$]*)
  | (?P<op>[^\s\w])
""", re.VERBOSE)
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/|(?<![\w\"'])#[^\n]*|<!--.*?-->", re.S)


@dataclass
class Doc:
    path: str
    literal: list[int]
    structural: list[int]
    norm_hash: str
    strings: set[str]


def tokens(text: str, mode: str) -> list[str]:
    text = COMMENT.sub(" ", text)
    out = []
    for m in TOKEN.finditer(text):
        kind = m.lastgroup
        v = m.group(0)
        if mode == "literal":
            out.append(v.lower() if kind == "id" else v)
        else:
            if kind == "id":
                out.append(v if v in KEYWORDS else "V")
            elif kind == "num":
                out.append("N")
            elif kind == "str":
                out.append("S")
            else:
                out.append(v)
    return out


def winnow(toks: list[str]) -> list[int]:
    if len(toks) < K:
        return []
    hashes = [int.from_bytes(hashlib.blake2b("\x1f".join(toks[i:i + K]).encode(), digest_size=8).digest(), "big")
              for i in range(len(toks) - K + 1)]
    fps, last = [], -1
    for i in range(max(1, len(hashes) - W + 1)):
        window = hashes[i:i + W]
        j = min(range(len(window)), key=lambda x: (window[x], -x))
        if i + j != last:
            fps.append(window[j])
            last = i + j
    return fps


def literals(text: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\"((?:\\.|[^\"\\\n]){%d,})\"|'((?:\\.|[^'\\\n]){%d,})'|`([^`]{%d,})`" % (MIN_LIT, MIN_LIT, MIN_LIT), text):
        s = (m.group(1) or m.group(2) or m.group(3) or "").strip()
        if len(s) >= MIN_LIT and re.search(r"[A-Za-z]{3,}\s+[A-Za-z]{3,}", s) and not re.match(r"^https?://", s):
            out.add(s)
    return out


def make_doc(path: str, text: str) -> Doc:
    lit = tokens(text, "literal")
    return Doc(path=path, literal=winnow(lit), structural=winnow(tokens(text, "structural")),
               norm_hash=hashlib.sha256(" ".join(lit).encode()).hexdigest() if len(lit) >= K else "",
               strings=literals(text))


def iter_files(src: Path):
    """Yield (relpath, bytes) from a directory or a sealed tar.gz."""
    if src.is_file() and src.name.endswith((".tar.gz", ".tgz")):
        with tarfile.open(src, "r:gz") as t:
            for m in t.getmembers():
                if not m.isfile() or m.size > 5 * 2**20:
                    continue
                parts = Path(m.name).parts[1:]  # drop top-level dir
                if not parts or any(p in SKIP_DIRS for p in parts):
                    continue
                f = t.extractfile(m)
                if f:
                    yield "/".join(parts), f.read()
        return
    for p in sorted(src.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        rel = p.relative_to(src)
        if any(x in SKIP_DIRS for x in rel.parts) or p.stat().st_size > 5 * 2**20:
            continue
        if p.name in ("CLEAN_ROOM_CERT.md", "REBIRTH.md"):
            continue  # provenance files legitimately name the source
        yield str(rel).replace("\\", "/"), p.read_bytes()


def phash(data: bytes) -> int | None:
    try:
        from PIL import Image  # optional
    except ImportError:
        return None
    try:
        im = Image.open(io.BytesIO(data)).convert("L").resize((9, 8))
        px = list(im.getdata())
        return sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1])
    except Exception:
        return None


def load(src: Path):
    docs, assets = {}, {}
    for rel, data in iter_files(src):
        ext = Path(rel).suffix.lower()
        if ext in CODE_EXT:
            docs[rel] = make_doc(rel, data.decode("utf-8", errors="replace"))
        elif ext in ASSET_EXT:
            assets[rel] = (hashlib.sha256(data).hexdigest(), phash(data))
    return docs, assets


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--rebuild", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fail-at", type=float, default=0.30)
    ap.add_argument("--review-at", type=float, default=0.12)
    a = ap.parse_args()

    sdocs, sassets = load(a.source)
    rdocs, rassets = load(a.rebuild)

    # inverted index: fingerprint -> source files
    idx_lit: dict[int, set[str]] = defaultdict(set)
    idx_str: dict[int, set[str]] = defaultdict(set)
    for d in sdocs.values():
        for h in d.literal:
            idx_lit[h].add(d.path)
        for h in d.structural:
            idx_str[h].add(d.path)
    src_hashes = {d.norm_hash: d.path for d in sdocs.values() if d.norm_hash}
    src_strings = set().union(*[d.strings for d in sdocs.values()]) if sdocs else set()

    files, total_fp, total_shared = [], 0, 0
    for d in rdocs.values():
        fp = set(d.literal)
        sfp = set(d.structural)
        if not fp:
            continue
        shared = [h for h in fp if h in idx_lit]
        sshared = [h for h in sfp if h in idx_str]
        best = defaultdict(int)
        for h in shared:
            for s in idx_lit[h]:
                best[s] += 1
        top = max(best.items(), key=lambda x: x[1]) if best else (None, 0)
        lit_sim = len(shared) / len(fp)
        str_sim = len(sshared) / len(sfp) if sfp else 0.0
        total_fp += len(fp)
        total_shared += len(shared)
        files.append({
            "file": d.path, "literal_similarity": round(lit_sim, 3),
            "structural_similarity": round(str_sim, 3),
            "shared_fingerprints": len(shared), "structural_shared": len(sshared),
            "closest_source_file": top[0],
            "identical_to": src_hashes.get(d.norm_hash),
        })
    files.sort(key=lambda f: (f["identical_to"] is None, -f["literal_similarity"]))

    copied_strings = sorted({s for d in rdocs.values() for s in d.strings} & src_strings)
    asset_hits = []
    shash = {v[0]: k for k, v in sassets.items()}
    for rel, (h, ph) in rassets.items():
        if h in shash:
            asset_hits.append({"rebuild": rel, "source": shash[h], "match": "identical bytes"})
        elif ph is not None:
            for srel, (_, sph) in sassets.items():
                if sph is not None and bin(ph ^ sph).count("1") <= 6:
                    asset_hits.append({"rebuild": rel, "source": srel, "match": "perceptually similar"})
                    break

    overall = total_shared / total_fp if total_fp else 0.0
    def is_fail(f):
        if f["identical_to"]:
            return True
        if f["literal_similarity"] >= a.fail_at and f["shared_fingerprints"] >= 15:
            return True
        # copied, then identifiers renamed: near-identical token structure
        return f["structural_similarity"] >= 0.80 and f["structural_shared"] >= 15

    def is_review(f):
        return ((f["literal_similarity"] >= a.review_at and f["shared_fingerprints"] >= 8) or
                (f["structural_similarity"] >= 0.50 and f["structural_shared"] >= 10))

    fail_files = [f for f in files if is_fail(f)]
    review_files = [f for f in files if f not in fail_files and is_review(f)]
    verdict = "FAIL" if (fail_files or any(x["match"] == "identical bytes" for x in asset_hits)) else \
              "REVIEW" if (review_files or copied_strings or asset_hits) else "PASS"

    a.out.mkdir(parents=True, exist_ok=True)
    report = {
        "verdict": verdict, "overall_literal_similarity": round(overall, 4),
        "source_files": len(sdocs), "rebuild_files": len(rdocs),
        "thresholds": {"fail_at": a.fail_at, "review_at": a.review_at, "k": K, "w": W},
        "fail_files": fail_files, "review_files": review_files,
        "copied_strings": copied_strings[:200], "asset_matches": asset_hits,
        "perceptual_hash": "enabled" if any(v[1] is not None for v in rassets.values()) else "unavailable (pip install pillow to enable)",
        "all_files": files,
    }
    (a.out / "copy-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    L = ["# Copy-Detection Report", "",
         f"## Verdict: {verdict}", "",
         f"- Overall literal similarity: **{overall:.1%}** of rebuild fingerprints also occur in the source",
         f"- Files compared: {len(rdocs)} rebuild vs {len(sdocs)} source",
         f"- Method: winnowing k={K}, w={W}; literal + structural normalisation", ""]
    if fail_files:
        L.append("## FAIL — copied code (must be rewritten from the spec)")
        L += [f"- `{f['file']}` — " + (f"identical to `{f['identical_to']}`" if f["identical_to"] else
              f"{f['literal_similarity']:.0%} literal / {f['structural_similarity']:.0%} structural overlap with `{f['closest_source_file']}`") for f in fail_files]
        L.append("")
    if review_files:
        L.append("## REVIEW — elevated similarity")
        L += [f"- `{f['file']}` — literal {f['literal_similarity']:.0%}, structural {f['structural_similarity']:.0%} (closest: `{f['closest_source_file']}`)" for f in review_files]
        L.append("")
    if copied_strings:
        L.append(f"## Verbatim text copied from source ({len(copied_strings)})")
        L += [f"- \"{s[:120]}\"" for s in copied_strings[:40]]
        L.append("")
    if asset_hits:
        L.append("## Asset matches")
        L += [f"- `{x['rebuild']}` ← `{x['source']}` ({x['match']})" for x in asset_hits]
        L.append("")
    L += ["## Interpretation",
          "- Small overlap (under ~5%) is normal: shared idioms, framework boilerplate, standard library calls.",
          "- Structural similarity alone is expected when you rebuild the same behaviour; it becomes a concern only alongside literal overlap or copied text.",
          f"- Perceptual image hashing: {report['perceptual_hash']}."]
    (a.out / "copy-report.md").write_text("\n".join(L), encoding="utf-8")
    print(f"Copy-detect: {verdict} (overall {overall:.1%}, {len(fail_files)} fail, {len(review_files)} review, "
          f"{len(copied_strings)} strings, {len(asset_hits)} assets)", file=sys.stderr)
    return {"PASS": 0, "REVIEW": 1, "FAIL": 2}[verdict]


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
