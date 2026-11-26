#!/usr/bin/env python3
"""
tokens_extract.py — Pull design tokens from fetched CSS.

Produces tokens.json with color palette, font families, type scale,
spacing values, border radii, and shadow definitions — all as abstract
tokens, never as the original's exact selectors.

Stdlib only.

Usage:
    python tokens_extract.py <quarantine> --out <output_dir>
"""

from __future__ import annotations

import argparse
import colorsys
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path


HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})\b")
RGB_RE = re.compile(r"rgba?\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")
FONT_RE = re.compile(r"font-family\s*:\s*([^;]+);", re.IGNORECASE)
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*([0-9.]+)(px|rem|em)", re.IGNORECASE)
SPACING_RE = re.compile(r"(?:padding|margin|gap)[^:]*:\s*([0-9.]+)(px|rem)", re.IGNORECASE)
RADIUS_RE = re.compile(r"border-radius\s*:\s*([0-9.]+)(px|rem|%)", re.IGNORECASE)
SHADOW_RE = re.compile(r"box-shadow\s*:\s*([^;]+);", re.IGNORECASE)


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) >= 6:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return 0, 0, 0


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return "#{:02x}{:02x}{:02x}".format(r, g, b)


def luminance_for_sort(r: int, g: int, b: int) -> float:
    # cluster by hue+lightness for sane ordering
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return h * 100 + l


def collect_css(root: Path) -> str:
    buf = []
    for p in root.rglob("*.css"):
        try:
            buf.append(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    # Also pull style blocks from HTML
    for p in root.rglob("*.html"):
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"<style[^>]*>(.*?)</style>", txt, re.DOTALL | re.IGNORECASE):
            buf.append(m.group(1))
    return "\n".join(buf)


def extract_colors(css: str, top_n: int = 10) -> dict:
    counter: Counter = Counter()
    for m in HEX_RE.finditer(css):
        h = m.group(1)
        if len(h) in (3, 6):
            r, g, b = hex_to_rgb(h)
            counter[(r, g, b)] += 1
    for m in RGB_RE.finditer(css):
        counter[(int(m.group(1)), int(m.group(2)), int(m.group(3)))] += 1

    top = counter.most_common(top_n * 3)
    # Dedupe near-identical colors
    kept: list[tuple[tuple[int, int, int], int]] = []
    for rgb, n in top:
        if all(abs(rgb[0] - k[0][0]) + abs(rgb[1] - k[0][1]) + abs(rgb[2] - k[0][2]) > 20 for k in kept):
            kept.append((rgb, n))
        if len(kept) >= top_n:
            break
    kept.sort(key=lambda x: luminance_for_sort(*x[0]))

    palette = {}
    for i, (rgb, n) in enumerate(kept):
        palette[f"color-{i:02d}"] = {
            "hex": rgb_to_hex(*rgb),
            "rgb": list(rgb),
            "occurrences": n,
        }
    return palette


def extract_fonts(css: str) -> list[str]:
    seen = Counter()
    for m in FONT_RE.finditer(css):
        stack = m.group(1).strip()
        # take first family
        first = stack.split(",")[0].strip().strip("'\"")
        if first and len(first) < 60:
            seen[first] += 1
    return [name for name, _ in seen.most_common(6)]


def extract_type_scale(css: str) -> list[dict]:
    sizes: Counter = Counter()
    for m in FONT_SIZE_RE.finditer(css):
        val = float(m.group(1))
        unit = m.group(2).lower()
        # normalize to px assuming 16px root
        px = val * 16 if unit == "rem" else val * 16 if unit == "em" else val
        if 8 <= px <= 96:
            sizes[round(px)] += 1
    scale = []
    for px, n in sorted(sizes.items()):
        scale.append({"px": px, "occurrences": n})
    return scale


def extract_spacing(css: str) -> list[dict]:
    vals: Counter = Counter()
    for m in SPACING_RE.finditer(css):
        v = float(m.group(1))
        unit = m.group(2).lower()
        px = v * 16 if unit == "rem" else v
        if 0 < px <= 128:
            vals[round(px)] += 1
    return [{"px": px, "occurrences": n} for px, n in sorted(vals.items())]


def extract_radii(css: str) -> list[dict]:
    vals: Counter = Counter()
    for m in RADIUS_RE.finditer(css):
        v = float(m.group(1))
        unit = m.group(2).lower()
        if unit == "%":
            vals["full"] += 1
            continue
        px = v * 16 if unit == "rem" else v
        if 0 <= px <= 64:
            vals[round(px)] += 1
    out = []
    for k, n in sorted(vals.items(), key=lambda x: (isinstance(x[0], str), x[0])):
        out.append({"value": k if isinstance(k, str) else f"{k}px", "occurrences": n})
    return out


def extract_shadows(css: str) -> list[str]:
    seen: Counter = Counter()
    for m in SHADOW_RE.finditer(css):
        s = m.group(1).strip()
        if len(s) < 120 and s.lower() != "none":
            seen[s] += 1
    return [v for v, _ in seen.most_common(6)]


def write_sources(out: Path, source_count: dict) -> None:
    lines = ["# Tokens — Source Audit", "",
             "Each count is how many raw occurrences the token was derived from.",
             "Higher = stronger signal.", ""]
    for k, v in source_count.items():
        lines.append(f"- **{k}**: {v}")
    (out / "tokens-source.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("quarantine", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    css = collect_css(args.quarantine)
    if not css.strip():
        print("WARN: no CSS found in quarantine", file=sys.stderr)

    tokens = {
        "colors": extract_colors(css),
        "fonts": extract_fonts(css),
        "type_scale": extract_type_scale(css),
        "spacing": extract_spacing(css),
        "radii": extract_radii(css),
        "shadows": extract_shadows(css),
    }

    (args.out / "tokens.json").write_text(json.dumps(tokens, indent=2), encoding="utf-8")

    write_sources(args.out, {
        "colors_detected": len(tokens["colors"]),
        "fonts_detected": len(tokens["fonts"]),
        "type_sizes": len(tokens["type_scale"]),
        "spacing_values": len(tokens["spacing"]),
        "radii": len(tokens["radii"]),
        "shadows": len(tokens["shadows"]),
    })

    print(f"Tokens: {len(tokens['colors'])} colors, {len(tokens['fonts'])} fonts, {len(tokens['type_scale'])} sizes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
