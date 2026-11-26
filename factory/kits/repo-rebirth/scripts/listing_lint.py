#!/usr/bin/env python3
"""
listing_lint.py — Store / marketplace listing linter.

Validates listing.json against the rules in stages/12_launch/references/launch-checklist.md.

Stdlib only.

Usage:
    python listing_lint.py <listing.json> --out <output.md>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


REQUIRED = ["name", "tagline", "short_description", "long_description",
            "keywords", "category", "screenshots", "privacy_url", "support_url",
            "icon"]

NO_GO_WORDS = {"revolutionary", "game-changing", "disrupt", "ninja", "rockstar",
               "killer", "revolutionize"}


def lint(data: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    for field in REQUIRED:
        if field not in data or data[field] in (None, "", [], {}):
            errors.append(f"Missing required field: {field}")

    tagline = data.get("tagline", "")
    if len(tagline) > 60:
        errors.append(f"tagline > 60 chars ({len(tagline)})")
    elif len(tagline) > 50:
        warnings.append(f"tagline is {len(tagline)} chars — aim for < 50")

    short = data.get("short_description", "")
    if len(short) > 160:
        errors.append(f"short_description > 160 chars ({len(short)})")

    long_desc = data.get("long_description", "")
    word_count = len(long_desc.split())
    if word_count < 300:
        errors.append(f"long_description {word_count} words — need 300+")
    elif word_count > 600:
        errors.append(f"long_description {word_count} words — cap at 600")
    elif word_count < 400:
        warnings.append(f"long_description {word_count} words — aim for 400+")

    keywords = data.get("keywords", [])
    if isinstance(keywords, list):
        if len(keywords) < 5:
            errors.append(f"keywords count {len(keywords)} — need 5-10")
        elif len(keywords) > 10:
            errors.append(f"keywords count {len(keywords)} — cap at 10")

    # Keyword stuffing: any keyword appears > 3x across all text fields
    all_text = " ".join(str(v) for v in [tagline, short, long_desc] if v).lower()
    for kw in keywords if isinstance(keywords, list) else []:
        kw_lower = kw.lower().strip()
        if not kw_lower:
            continue
        # Word-boundary count so "d" doesn't match inside "word"
        n = len(re.findall(rf"\b{re.escape(kw_lower)}\b", all_text))
        if n > 3:
            errors.append(f"Keyword '{kw}' appears {n} times (stuffing — cap at 3)")

    screenshots = data.get("screenshots", [])
    if isinstance(screenshots, list) and len(screenshots) < 3:
        errors.append(f"screenshots {len(screenshots)} — need at least 3")

    if data.get("category", "").lower() in ("", "other", "misc"):
        errors.append("category too generic — be specific")

    # No-go words
    for text_field in ("tagline", "short_description", "long_description"):
        val = (data.get(text_field) or "").lower()
        for word in NO_GO_WORDS:
            if re.search(rf"\b{re.escape(word)}\b", val):
                errors.append(f"No-go word '{word}' in {text_field}")

    # Email in long description
    if re.search(r"\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", long_desc, re.IGNORECASE):
        warnings.append("Email in long_description — use support_url instead")

    # Privacy / support must look like URLs
    for url_field in ("privacy_url", "support_url"):
        val = data.get(url_field, "")
        if val and not re.match(r"^https?://", val):
            errors.append(f"{url_field} does not look like a URL: {val}")

    return errors, warnings


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("listing", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    if not args.listing.exists():
        print(f"ERROR: {args.listing} not found", file=sys.stderr)
        return 2

    try:
        data = json.loads(args.listing.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ERROR: invalid JSON: {e}", file=sys.stderr)
        return 2

    errors, warnings = lint(data)

    lines = ["# Listing Lint", "",
             f"**Errors**: {len(errors)}",
             f"**Warnings**: {len(warnings)}", ""]
    if errors:
        lines.append("## Errors (block deploy)")
        for e in errors:
            lines.append(f"- {e}")
        lines.append("")
    if warnings:
        lines.append("## Warnings")
        for w in warnings:
            lines.append(f"- {w}")
    if not errors and not warnings:
        lines.append("Clean. Ready for deploy gate.")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Listing lint: {len(errors)} errors, {len(warnings)} warnings", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
