"""The command manual (docs/operations/commands.md) is generated from build_parser(), so it can't drift (M73 part 7)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def _builder():
    spec = importlib.util.spec_from_file_location("build_commands", ROOT / "ops" / "scripts" / "build_commands.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_manual_matches_the_cli():
    b = _builder()
    assert b.OUT.read_text(encoding="utf-8") == b.render(), "run: python ops/scripts/build_commands.py"


def test_every_command_is_in_the_manual():
    from kbos.cli.main import build_parser
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    text = _builder().render()
    assert all(f"## kbos {name}" in text for name in sub.choices)
