#!/usr/bin/env python3
"""
contrast_check.py v3 — WCAG 2.1 contrast on the colour pairs actually used.

v2 bug: it tested every palette colour against every other one, so any real
palette (white + near-white + brand blue) failed and blocked deploy forever.

v3 checks only real pairings:
  tokens.json   a "pairs" list: [{"fg": "#111", "bg": "#fff", "role": "body"}]
                fg/bg may be hex or a colour-token name
  HTML/CSS      CSS rules that set both `color` and `background(-color)`

Roles and minimum ratios (WCAG 2.1):
  body   4.5   normal text (AA)          large  3.0   >=24px or >=19px bold
  ui     3.0   icons, borders, focus     cta    7.0   primary call-to-action (AAA)

Usage:
    python contrast_check.py <tokens.json | page.html> [--css more.css ...] --out report.md
Exit: 0 gate PASS, 1 gate FAIL, 3 nothing to evaluate.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MIN = {"body": 4.5, "large": 3.0, "ui": 3.0, "cta": 7.0}
HEX = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
RGB = re.compile(r"rgba?\(\s*(\d+)\s*[, ]\s*(\d+)\s*[, ]\s*(\d+)")
NAMED = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "blue": "#0000ff",
         "green": "#008000", "gray": "#808080", "grey": "#808080", "transparent": None}


def to_rgb(v: str | None):
    if not v:
        return None
    v = v.strip().lower()
    if v in NAMED:
        v = NAMED[v]
        if v is None:
            return None
    m = HEX.search(v)
    if m:
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = RGB.search(v)
    if m:
        return tuple(int(m.group(i)) for i in (1, 2, 3))
    return None


def lum(rgb) -> float:
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fg, bg) -> float:
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def pairs_from_tokens(tokens: dict) -> list[dict]:
    names = {}
    for k, v in (tokens.get("colors") or {}).items():
        names[k] = v.get("hex") if isinstance(v, dict) else v
    out = []
    for p in tokens.get("pairs") or []:
        fg = names.get(p.get("fg"), p.get("fg"))
        bg = names.get(p.get("bg"), p.get("bg"))
        out.append({"fg": fg, "bg": bg, "role": p.get("role", "body"), "where": p.get("name", f"{p.get('fg')} on {p.get('bg')}")})
    return out


def pairs_from_css(css: str) -> list[dict]:
    out = []
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = m.group(1).strip(), m.group(2)
        fg = re.search(r"(?<![-\w])color\s*:\s*([^;]+)", body)
        bg = re.search(r"background(?:-color)?\s*:\s*([^;]+)", body)
        if fg and bg:
            role = "cta" if re.search(r"(?:cta|btn-primary|button\.primary|\.primary)", sel) else "body"
            out.append({"fg": fg.group(1), "bg": bg.group(1), "role": role, "where": sel[:60]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--css", type=Path, nargs="*", default=[])
    ap.add_argument("--tokens", type=Path, help="(v2 compat) extra tokens file with pairs")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    pairs: list[dict] = []
    for src in [a.source, *( [a.tokens] if a.tokens else [] )]:
        if src.suffix.lower() == ".json":
            pairs += pairs_from_tokens(json.loads(src.read_text(encoding="utf-8")))
        else:
            text = src.read_text(encoding="utf-8", errors="replace")
            css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", text, re.S | re.I)) if src.suffix.lower() in (".html", ".htm") else text
            for inline in re.finditer(r"style=\"([^\"]*)\"", text):
                css += "\n.inline{" + inline.group(1) + "}"
            pairs += pairs_from_css(css)
    for c in a.css:
        pairs += pairs_from_css(c.read_text(encoding="utf-8", errors="replace"))

    rows, skipped = [], 0
    for p in pairs:
        fg, bg = to_rgb(p["fg"]), to_rgb(p["bg"])
        if not fg or not bg:
            skipped += 1
            continue
        r = ratio(fg, bg)
        need = MIN.get(p["role"], 4.5)
        rows.append({**p, "ratio": round(r, 2), "need": need, "pass": r >= need})

    a.out.parent.mkdir(parents=True, exist_ok=True)
    fails = [r for r in rows if not r["pass"]]
    if not rows:
        gate = "NONE"
    else:
        gate = "PASS" if not fails else "FAIL"
    L = ["# Contrast Report (WCAG 2.1)", "", f"## Gate: {gate}", "",
         f"- Pairs evaluated: {len(rows)}  (unresolvable colours skipped: {skipped})",
         f"- Failing: {len(fails)}", ""]
    if gate == "NONE":
        L.append("No colour pairs found. Add a `pairs` list to tokens.json (fg/bg/role) so this gate can evaluate.")
    if fails:
        L += ["## Failing pairs", *[f"- {r['where']}: {r['fg']} on {r['bg']} = {r['ratio']}:1 (role {r['role']} needs {r['need']}:1)" for r in fails], ""]
    ok = [r for r in rows if r["pass"]]
    if ok:
        L += ["## Passing pairs", *[f"- {r['where']}: {r['ratio']}:1 (role {r['role']})" for r in ok[:40]]]
    a.out.write_text("\n".join(L), encoding="utf-8")
    print(f"Contrast gate: {gate} ({len(rows)} pairs, {len(fails)} failing)", file=sys.stderr)
    return {"PASS": 0, "FAIL": 1, "NONE": 3}[gate]


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
