"""The design gate (M44, after UI UX Pro Max): UI files a worker writes are checked against plain design rules.

Deterministic and fast, so it runs inside the compiler gate (runtime/codecheck.py) for .ts/.tsx/.jsx/.html/.css: an image
without alt text, a clickable div with no role, a focus outline removed with nothing in its place, text under 11px, an
icon-only button with no label, and UI built from HTML text (innerHTML and friends: build elements, never parse strings). Those are `error`s the worker must fix. `advice` (raw hex colours instead of tokens)
only shows in `kbos design check`. The full rules a reviewer applies live in factory/config/specialists/design-reviewer.md.
"""

from __future__ import annotations

import re
from pathlib import Path

SUFFIXES = {".ts", ".tsx", ".jsx", ".html", ".css"}
MIN_PX = 11

MSG = {
    "img-alt": "image without alt text (alt=\"\" if it's decoration)",
    "click-div": "clickable div/span with no role: use a <button>, or {...pressable(fn)} (role, tabIndex and keys)",
    "icon-button": "icon-only button with no aria-label or title: screen readers say just \"button\"",
}
# (id, level, regex, message): one line at a time
LINE_RULES = [
    ("html-string", "error", re.compile(r"\.(?:inner|outer)HTML\s*=(?!=)|insertAdjacentHTML\s*\(|dangerouslySetInnerHTML|document\.write\s*\("),
     "UI built from HTML text: build elements instead (JSX, createElement + textContent), so text can never become markup"),
    ("raw-hex", "advice", re.compile(r"(?<![\w-])(?<!--)(?:color|background|border|fill|stroke)[\w-]*\s*:\s*[^;]*#[0-9a-fA-F]{3,8}\b"),
     "raw colour: use a token (var(--…)) so light and dark themes stay in step"),
]
TAG_START = re.compile(r"<(img|div|span|li|button)\b")


def _tags(text: str):
    """(tag name, attribute text with {…} emptied, end offset, line) for each opening tag, read across lines and past
    `=>` inside {…}, so multi-line JSX and arrow functions don't confuse the rules."""
    for m in TAG_START.finditer(text):
        i, depth, quote, attrs = m.end(), 0, "", []
        while i < len(text):
            ch = text[i]
            if quote:
                quote = "" if ch == quote else quote
            elif ch in "\"'`" and depth == 0:
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            elif ch == ">" and depth == 0:
                break
            if depth == 0 or (depth == 1 and ch == "{"):
                attrs.append(ch)
            elif depth >= 1 and text.startswith("...", i) and text[i - 1] == "{":
                attrs.append("...")       # keep spread props visible: {...pressable(fn)} counts as a role
            i += 1
        yield m.group(1), "".join(attrs) + "}", i, text.count("\n", 0, m.start()) + 1


def _tag_rules(text: str) -> list[tuple[int, str]]:
    out = []
    for tag, attrs, end, line in _tags(text):
        if tag == "img" and not re.search(r"\balt\s*=", attrs):
            out.append((line, "img-alt"))
        elif tag in ("div", "span", "li") and re.search(r"\bonClick\s*=", attrs) and not re.search(r"\brole\s*=|\{\.\.\.", attrs):
            out.append((line, "click-div"))
        elif tag == "button" and not re.search(r"\b(?:aria-label|title)\s*=", attrs) \
                and re.match(r">\s*<[A-Z]\w*[^<>]*/>\s*</button>", text[end:end + 300]):
            out.append((line, "icon-button"))
    return out
FONT_PX = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px|fontSize\s*:\s*(\d+(?:\.\d+)?)\b")
OUTLINE_OFF = re.compile(r"outline\s*:\s*(?:none|0)\b")


def check_text(name: str, text: str, advice: bool = False) -> list[str]:
    """`name:line: [rule] message` for each problem. advice: include the non-blocking rules too."""
    out = []
    lines = text.splitlines()
    for n, rid in _tag_rules(text):
        if "kbos: allow design" not in lines[n - 1]:
            out.append(f"{name}:{n}: [{rid}] {MSG[rid]}")
    for n, line in enumerate(lines, 1):
        if "kbos: allow design" in line:
            continue
        for rid, level, rx, msg in LINE_RULES:
            if (level == "error" or advice) and rx.search(line):
                out.append(f"{name}:{n}: [{rid}] {msg}")
        for m in FONT_PX.finditer(line):
            px = float(m.group(1) or m.group(2))
            if 0 < px < MIN_PX:
                out.append(f"{name}:{n}: [tiny-text] {px:g}px text is too small to read: use {MIN_PX}px or more")
    if OUTLINE_OFF.search(text) and "focus-visible" not in text and ":focus" not in text:
        n = next((i for i, line in enumerate(lines, 1) if OUTLINE_OFF.search(line)), 1)
        out.append(f"{name}:{n}: [focus] outline removed with no :focus-visible style: keyboard users lose their place")
    return out


def check_file(path: Path, advice: bool = False) -> list[str]:
    if path.suffix.lower() not in SUFFIXES or not path.is_file():
        return []
    try:
        return check_text(path.name, path.read_text(encoding="utf-8"), advice)
    except (OSError, UnicodeDecodeError):
        return []


def check_tree(root: Path, advice: bool = False) -> dict[str, list[str]]:
    """Every UI file under a folder (skips node_modules and build output) → its problems."""
    root = Path(root)
    files = [root] if root.is_file() else [p for p in root.rglob("*") if p.suffix.lower() in SUFFIXES
                                            and not {"node_modules", "dist", "build", ".next"} & set(p.parts)]
    found = {}
    for p in sorted(files):
        probs = check_file(p, advice)
        if probs:
            found[p.relative_to(root).as_posix() if root.is_dir() else p.name] = probs
    return found
