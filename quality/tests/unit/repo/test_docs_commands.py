"""Every `kbos <command>` the docs tell people to run is a real command (no renamed or removed verbs left behind)."""

import re
from pathlib import Path

from kbos.cli.main import build_parser

ROOT = Path(__file__).resolve().parents[4]
DOCS = [ROOT / "CLAUDE.md", ROOT / "README.md", *ROOT.glob("docs/**/*.md"), *ROOT.glob("*/CONTEXT.md"),
        *ROOT.glob("app/src/kbos/**/CONTEXT.md"), *ROOT.glob("factory/**/CONTEXT.md")]
# `kbos <verb>` inside inline code or a fenced block line; the verb is the first word after kbos
CMD = re.compile(r"(?:`|^\s*(?:\$ )?)kbos ([a-z][a-z-]*)(?=[\s`]|$)", re.M)   # not `kbos rf_1a2b` captions
# words that follow "kbos" in prose-like code without being a command (product name in paths, placeholders)
NOT_COMMANDS = {"x", "the"}
PRIVATE = {"references-private", "_archive", "data", "KB OS"}   # gitignored


def _commands() -> set[str]:
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    return set(sub.choices)


def test_documented_commands_exist():
    known = _commands()
    missing = {}
    for doc in DOCS:
        if not doc.is_file() or "decisions" in doc.parts or doc.parts[len(ROOT.parts)] in PRIVATE:
            continue                                                # ADRs record history; private folders aren't shipped
        for verb in CMD.findall(doc.read_text(encoding="utf-8", errors="replace")):
            if verb not in known and verb not in NOT_COMMANDS:
                missing.setdefault(verb, set()).add(doc.relative_to(ROOT).as_posix())
    assert not missing, f"documented but not a kbos command: {missing}"
