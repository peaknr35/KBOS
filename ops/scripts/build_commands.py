"""Build docs/operations/commands.md, the command manual, from `build_parser()` so it can't drift (M73 part 7).

Run it after adding or changing a `kbos` command: `python ops/scripts/build_commands.py`.
`--check` exits 1 when the page is out of date (the test in quality/tests/unit/repo/test_command_manual.py runs it).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
OUT = ROOT / "docs" / "operations" / "commands.md"

HEAD = """# The `kbos` command manual

Generated from the CLI itself by `python ops/scripts/build_commands.py`; never edit it by hand (a test fails when
it drifts). Every command also answers `kbos <command> --help`. For what to run first, see
[../START-HERE.md](../START-HERE.md).
"""


def _subs(p: argparse.ArgumentParser) -> argparse._SubParsersAction | None:
    return next((a for a in p._actions if isinstance(a, argparse._SubParsersAction)), None)


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split()).replace("|", "\\|")


def _usage(name: str, p: argparse.ArgumentParser) -> list[str]:
    rows = []
    for a in p._actions:
        if isinstance(a, (argparse._HelpAction, argparse._SubParsersAction)) or a.help == argparse.SUPPRESS:
            continue
        flag = ", ".join(a.option_strings) or a.dest
        if a.choices and not a.option_strings:
            flag = f"{a.dest}: " + " · ".join(map(str, a.choices))
        rows.append(f"| `{flag}` | {_one_line(a.help)} |")
    return rows


def render() -> str:
    from kbos.cli.main import build_parser
    sub = _subs(build_parser())
    helps = {c.dest: c.help for c in sub._choices_actions}
    out = [HEAD, "| Command | What it does |", "|---|---|"]
    names = sorted(sub.choices)
    out += [f"| [`kbos {n}`](#kbos-{n}) | {_one_line(helps.get(n))} |" for n in names]
    for n in names:
        p = sub.choices[n]
        out += ["", f"## kbos {n}", _one_line(helps.get(n) or p.description) or "(no description yet)"]
        rows = _usage(n, p)
        if rows:
            out += ["", "| Option | Meaning |", "|---|---|", *rows]
        inner = _subs(p)
        if inner:
            ih = {c.dest: c.help for c in inner._choices_actions}
            out += ["", "| Subcommand | What it does |", "|---|---|"]
            out += [f"| `kbos {n} {s}` | {_one_line(ih.get(s))} |" for s in sorted(inner.choices)]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != text:
            print(f"{OUT.relative_to(ROOT)} is out of date: run python ops/scripts/build_commands.py")
            return 1
        print("command manual: current")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({text.count(chr(10) + '## kbos ')} commands)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
