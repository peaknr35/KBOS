"""changelog/ is the source and CHANGELOG.md is built from it: they never drift apart, every entry has its own heading,
and the unreleased entries keep a clean order."""

from __future__ import annotations

import re
import sys

from kbos.paths import ROOT

sys.path.insert(0, str(ROOT / "ops" / "scripts"))
import build_changelog as B  # noqa: E402


def test_changelog_md_is_built_from_the_folder():
    built = B.build()
    current = (ROOT / "changelog" / "CHANGELOG.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert built == current, "CHANGELOG.md is out of date: run python ops/scripts/build_changelog.py"


def test_every_entry_starts_with_its_own_heading():
    entries = [p for p in (ROOT / "changelog").rglob("*.md") if p.name not in ("_header.md", "CONTEXT.md", "CHANGELOG.md")]
    assert entries
    for p in entries:
        assert p.read_text(encoding="utf-8").startswith("## "), p


def test_unreleased_numbers_are_unique_and_headed_unreleased():
    files = sorted((ROOT / "changelog" / "unreleased").glob("[0-9][0-9][0-9]-*.md"))
    numbers = [int(p.name[:3]) for p in files]
    assert len(numbers) == len(set(numbers)), "two unreleased entries share a number"
    for p in files:
        assert p.read_text(encoding="utf-8").startswith("## Unreleased"), p


def test_release_files_are_named_by_their_heading():
    for p in (ROOT / "changelog").glob("*.md"):
        if B.VERSION.match(p.stem):
            m = re.match(r"## (\S+) ", p.read_text(encoding="utf-8"))
            assert m and m.group(1) == p.stem, p


def test_a_new_entry_lands_on_top(tmp_path):
    import shutil
    folder = tmp_path / "changelog"
    shutil.copytree(ROOT / "changelog", folder)
    newest = max(int(p.name[:3]) for p in (folder / "unreleased").glob("[0-9][0-9][0-9]-*.md"))
    (folder / "unreleased" / f"{newest + 1:03d}-test.md").write_text("## Unreleased — a test entry\n\n- hello\n\n",
                                                                   encoding="utf-8")
    first_heading = re.search(r"(?m)^## .*$", B.build(folder)).group(0)
    assert first_heading == "## Unreleased — a test entry"
