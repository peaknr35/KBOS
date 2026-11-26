#!/usr/bin/env python3
"""
parity_score.py — Weighted parity scoring + trajectory projection.

Reads SPEC.md to enumerate features, maps each to a weight class
(must/should/could), reads verify-report.md for current status, and
projects parity at t+1w, t+1mo, t+3mo based on historical velocity.

Stdlib only.

Usage:
    python parity_score.py --spec SPEC.md --verify verify-report.md \
                           --rebuild <project_dir> --out <output_dir>
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


WEIGHTS = {"must": 5, "should": 3, "could": 1}
EFFORT_HOURS = {"S": 2, "M": 8, "L": 24, "XL": 80}


@dataclass
class Feature:
    name: str
    weight_class: str   # must | should | could
    status: str         # shipped | partial | planned | skipped
    effort: str         # S M L XL
    source: str         # where in SPEC it came from


def parse_spec(path: Path) -> list[Feature]:
    """Pull features from SPEC.md. Each ## block = one feature.
    Weight class comes from a `[must]`, `[should]`, `[could]` tag on the
    heading line if present; default is `should`.
    """
    features: list[Feature] = []
    if not path.exists():
        return features
    text = path.read_text(encoding="utf-8", errors="replace")
    # Split on ## headings
    blocks = re.split(r"^##\s+", text, flags=re.MULTILINE)
    for block in blocks[1:]:
        first_line = block.splitlines()[0].strip()
        # Extract tag
        tag_m = re.search(r"\[(must|should|could)\]", first_line, re.IGNORECASE)
        weight_class = tag_m.group(1).lower() if tag_m else "should"
        # Extract effort if present
        eff_m = re.search(r"\[(S|M|L|XL)\]", first_line)
        effort = eff_m.group(1) if eff_m else "M"
        # Clean name
        name = re.sub(r"\[(must|should|could|S|M|L|XL)\]", "", first_line, flags=re.IGNORECASE).strip()
        features.append(Feature(
            name=name[:120] or "unnamed",
            weight_class=weight_class,
            status="planned",
            effort=effort,
            source="SPEC.md",
        ))
    return features


STOP_WORDS = {"the", "and", "for", "with", "notes", "note", "item", "items", "data", "case"}


def _toks(s: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]{3,}", s.lower()):
        if w in STOP_WORDS:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def parse_verify_json(path: Path, features: list[Feature]) -> bool:
    """Map verify cases to features. Preferred: case files named '<feature-slug>__<case>'.
    Fallback: shared words between case name and feature name."""
    if not path.exists():
        return False
    rows = json.loads(path.read_text(encoding="utf-8"))
    for f in features:
        slug = re.sub(r"[^a-z0-9]+", "-", f.name.lower()).strip("-")
        ft = _toks(f.name)
        mine = [r for r in rows if Path(r["case"]).name.split("__")[0] == slug] or \
               [r for r in rows if ft & _toks(Path(r["case"]).stem)]
        if not mine:
            continue
        f.source = f"SPEC.md + {len(mine)} verify case(s)"
        if all(r["result"] == "match" for r in mine):
            f.status = "shipped"
        elif any(r["result"] == "match" for r in mine):
            f.status = "partial"
    return True


def parse_verify(path: Path, features: list[Feature]) -> None:
    """Match features against verify-report to set status."""
    if path.with_suffix(".json").exists() and parse_verify_json(path.with_suffix(".json"), features):
        return
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8", errors="replace").lower()
    for f in features:
        name_l = f.name.lower()
        if not name_l:
            continue
        # crude: if feature name appears in report with "match"/"pass" near it → shipped
        # if with "mismatch"/"fail" nearby → partial
        idx = text.find(name_l)
        if idx < 0:
            continue
        window = text[max(0, idx - 100): idx + 200]
        if any(w in window for w in ("match", "pass", "ok", "shipped")):
            f.status = "shipped"
        elif any(w in window for w in ("mismatch", "fail", "partial", "missing")):
            f.status = "partial"


def score(features: list[Feature]) -> dict:
    in_scope = [f for f in features if f.status != "skipped"]
    denom = sum(WEIGHTS[f.weight_class] for f in in_scope)
    if denom == 0:
        return {"score": 0.0, "shipped_weight": 0, "partial_weight": 0, "total_weight": 0}
    shipped = sum(WEIGHTS[f.weight_class] for f in in_scope if f.status == "shipped")
    partial = sum(WEIGHTS[f.weight_class] for f in in_scope if f.status == "partial") * 0.5
    return {
        "score": round((shipped + partial) / denom, 4),
        "shipped_weight": shipped,
        "partial_weight": partial,
        "total_weight": denom,
        "feature_counts": {
            "shipped": sum(1 for f in in_scope if f.status == "shipped"),
            "partial": sum(1 for f in in_scope if f.status == "partial"),
            "planned": sum(1 for f in in_scope if f.status == "planned"),
            "skipped": sum(1 for f in features if f.status == "skipped"),
        },
    }


def trajectory(current_score: float, total_weight: float, remaining: float,
               velocity_per_week: float) -> list[dict]:
    """Project parity at t+1w, t+1mo (4w), t+3mo (12w)."""
    out = []
    for label, weeks in [("t+1w", 1), ("t+1mo", 4), ("t+3mo", 12)]:
        added = min(velocity_per_week * weeks, remaining)
        projected = min(current_score + added / total_weight, 1.0) if total_weight else 0.0
        out.append({"at": label, "projected_score": round(projected, 4), "weight_added": round(added, 2)})
    return out


def next_best(features: list[Feature]) -> list[dict]:
    planned = [f for f in features if f.status in ("planned", "partial")]
    ranked = []
    for f in planned:
        weight = WEIGHTS[f.weight_class]
        hours = EFFORT_HOURS.get(f.effort, 8)
        gain = weight / hours
        ranked.append({
            "name": f.name,
            "weight_class": f.weight_class,
            "weight": weight,
            "status": f.status,
            "effort": f.effort,
            "hours": hours,
            "parity_gain_per_hour": round(gain, 3),
        })
    ranked.sort(key=lambda r: r["parity_gain_per_hour"], reverse=True)
    return ranked


def write_report(out: Path, features: list[Feature], s: dict, traj: list[dict], nb: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)

    # parity-matrix.csv
    with (out / "parity-matrix.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "weight_class", "weight", "status", "effort", "source"])
        for feat in features:
            w.writerow([feat.name, feat.weight_class, WEIGHTS[feat.weight_class],
                        feat.status, feat.effort, feat.source])

    # parity-report.md
    pct = round(s["score"] * 100, 1)
    lines = [
        "# Parity Report",
        "",
        f"## Current parity: **{pct}%**",
        "",
        f"- Weighted total (in-scope): {s['total_weight']}",
        f"- Weighted shipped: {s['shipped_weight']}",
        f"- Weighted partial (0.5x): {s['partial_weight']}",
        "",
        "### Feature counts",
    ]
    for k, v in s["feature_counts"].items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## Trajectory")
    for t in traj:
        lines.append(f"- {t['at']}: ~{round(t['projected_score']*100, 1)}% (adds {t['weight_added']} weight)")
    lines.append("")
    lines.append("## Top 5 next-best features")
    for feat in nb[:5]:
        lines.append(f"- **{feat['name']}** ({feat['weight_class']}, {feat['effort']} / ~{feat['hours']}h) — gain {feat['parity_gain_per_hour']} per hour")
    (out / "parity-report.md").write_text("\n".join(lines), encoding="utf-8")

    # trajectory.csv
    with (out / "trajectory.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["at", "projected_score", "weight_added"])
        for t in traj:
            w.writerow([t["at"], t["projected_score"], t["weight_added"]])

    # next-best.md
    nb_lines = ["# Next-Best Features (ranked by parity gain / hour)", ""]
    for i, feat in enumerate(nb, 1):
        nb_lines.append(f"{i}. **{feat['name']}**")
        nb_lines.append(f"   - weight: {feat['weight']} ({feat['weight_class']})")
        nb_lines.append(f"   - effort: {feat['effort']} (~{feat['hours']}h)")
        nb_lines.append(f"   - gain: {feat['parity_gain_per_hour']} / hr")
    (out / "next-best.md").write_text("\n".join(nb_lines), encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--verify", type=Path)
    p.add_argument("--rebuild", type=Path)
    p.add_argument("--velocity", type=float, default=4.0,
                   help="Weight-points shipped per week (rolling avg). Default 4.")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    features = parse_spec(args.spec)
    if args.verify and args.verify.exists():
        parse_verify(args.verify, features)

    s = score(features)
    remaining = s["total_weight"] - s["shipped_weight"] - s["partial_weight"]
    traj = trajectory(s["score"], s["total_weight"], remaining, args.velocity)
    nb = next_best(features)
    write_report(args.out, features, s, traj, nb)

    print(f"Parity: {round(s['score']*100, 1)}% ({s['feature_counts']})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
