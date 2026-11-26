#!/usr/bin/env python3
"""
Website ICM status scanner — derive build status from the files, never by hand.

Walks a website-ICM workspace and reports each feature's status by reading the
`status:` field in `features/*/spec.md` frontmatter. This is invariant #9: the
filesystem is the state machine; status is a scan, not a meeting.

Usage:
    python status.py [workspace_dir]        # defaults to current directory

Prints a table and an overall verdict. Exit code 0 if every feature is
`verified`, else 1 — so it doubles as a launch gate.
"""
import sys, re
from pathlib import Path

ORDER = ["planned", "specced", "built", "verified"]
MARK = {"planned": "[ ]", "specced": "[.]", "built": "[o]", "verified": "[x]"}


def read_status(spec: Path) -> str:
    text = spec.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^---\s*(.*?)\s*---", text, re.S | re.M)
    block = m.group(1) if m else text
    s = re.search(r"^\s*status:\s*([a-zA-Z-]+)", block, re.M)
    return s.group(1).strip().lower() if s else "unknown"


def feature_specs(root: Path):
    """One contract file per feature dir: spec.md (build) or CONTEXT.md (restructure overlay)."""
    fdir = root / "features"
    if fdir.exists():
        out = []
        for d in sorted(p for p in fdir.iterdir() if p.is_dir()):
            spec = d / "spec.md"
            ctx = d / "CONTEXT.md"
            out.append(spec if spec.exists() else ctx)
        return [p for p in out if p.exists()]
    return []


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    feats = feature_specs(root)
    # Page Library / Content Bundle fall back to pages/ or content/
    if not feats:
        for alt in ("pages", "content"):
            feats = sorted((root / alt).glob("**/*.md"))
            if feats:
                break

    if not feats:
        print(f"No feature/page specs found under {root}.")
        print("Expected features/*/spec.md (Feature Umbrella) or pages|content/*.md.")
        return 1

    print(f"\n  Website ICM status - {root.name}\n  " + "-" * 44)
    counts = {k: 0 for k in ORDER}
    unknown = 0
    for spec in feats:
        name = spec.parent.name if spec.name in ("spec.md", "CONTEXT.md") else spec.stem
        st = read_status(spec)
        counts[st] = counts.get(st, 0) + 1 if st in counts else 0
        if st not in ORDER:
            unknown += 1
        print(f"  {MARK.get(st,'?')}  {name:<28} {st}")

    total = len(feats)
    done = counts.get("verified", 0)
    print("  " + "-" * 44)
    print(f"  {done}/{total} verified   " +
          "  ".join(f"{k}:{counts.get(k,0)}" for k in ORDER))
    if done == total and unknown == 0:
        print("  VERDICT: all features verified - launch gate open.\n")
        return 0
    nxt = next((s.parent.name if s.name in ("spec.md", "CONTEXT.md") else s.stem
                for s in feats if read_status(s) != "verified"), None)
    print(f"  VERDICT: not done. Next unbuilt/unverified: {nxt}\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
