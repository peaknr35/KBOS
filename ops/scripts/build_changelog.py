"""Build changelog/CHANGELOG.md from the entry files beside it (the entries are the source; CHANGELOG.md is what users,
`kbos update` and What's new read).

    changelog/_header.md            the title and intro at the top
    changelog/unreleased/NNN-*.md   one file per unreleased change; higher NNN = newer = higher in the file
    changelog/<version>.md          one file per release (e.g. 2026.10.29.1.md), newest version first
    changelog/earlier.md            the last section

Each entry file starts with its own `## ` heading. Files are joined in that order, unchanged.

Usage: python ops/scripts/build_changelog.py           write CHANGELOG.md
       python ops/scripts/build_changelog.py --check   exit 1 if CHANGELOG.md is out of date (a test runs this)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "changelog"
TARGET = FOLDER / "CHANGELOG.md"
VERSION = re.compile(r"^\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?$")


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def _version_key(name: str) -> tuple[int, ...]:
    return tuple(int(x) for x in name.split("."))


def build(folder: Path = FOLDER) -> str:
    unreleased = sorted((folder / "unreleased").glob("[0-9][0-9][0-9]-*.md"), key=lambda p: int(p.name[:3]), reverse=True)
    releases = sorted((p for p in folder.glob("*.md") if VERSION.match(p.stem)), key=lambda p: _version_key(p.stem), reverse=True)
    parts = [folder / "_header.md", *unreleased, *releases]
    if (folder / "earlier.md").is_file():
        parts.append(folder / "earlier.md")
    for p in parts[1:]:
        if not _read(p).startswith("## "):
            raise SystemExit(f"{p.relative_to(ROOT)}: an entry must start with its own '## ' heading")
    return "".join(_read(p) for p in parts)


def main() -> int:
    text = build()
    if "--check" in sys.argv:
        current = _read(TARGET) if TARGET.is_file() else ""
        if current != text:
            print("changelog/CHANGELOG.md is out of date: run python ops/scripts/build_changelog.py")
            return 1
        print("changelog/CHANGELOG.md matches its entry files")
        return 0
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print("wrote changelog/CHANGELOG.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
