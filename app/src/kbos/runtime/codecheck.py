"""The compiler gate (M39): code a worker wrote is checked before its answer counts.

The lesson from Rust's borrow checker: a compiler that refuses broken code and says which line broke which rule turns
an agent's mistake into an error it can read and fix, before anything ships. KBOS does the same for the files a
worker wrote in its task: Python is compiled and checked with ruff's error-only rules (syntax, undefined names),
JavaScript with `node --check`, JSON / YAML / TOML are parsed. Errors go back to the worker as an observation, at
most GATE_ROUNDS times (runtime/turn_loop.py).

Only checks that write nothing run by themselves. Builds (`cargo check`, `tsc`, a project's tests) write build
folders, so they stay `shell_run` commands that wait for your approval. A missing tool is skipped, never an error.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

GATE_ROUNDS = 2
TIMEOUT_S = 30
MAX_ERRORS = 12
RUFF_RULES = "E9,F63,F7,F82"        # the "this can't run" set: syntax errors, broken comparisons, undefined names
CODE_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".json", ".yaml", ".yml", ".toml"}


def _ruff() -> list[str] | None:
    exe = Path(sys.executable).with_name("ruff.exe" if sys.platform == "win32" else "ruff")
    if exe.is_file():
        return [str(exe)]
    found = shutil.which("ruff")
    return [found] if found else None


def _run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return -1, f"(check skipped: {type(exc).__name__})"
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def check_file(path: Path) -> list[str]:
    """`name:line: message` for each problem; [] when the file is fine or isn't a kind KBOS checks."""
    suffix, name = path.suffix.lower(), path.name
    from .designcheck import SUFFIXES as UI_SUFFIXES
    if suffix in UI_SUFFIXES:                         # M44: UI files go through the design gate instead
        from .designcheck import check_file as design
        return design(path)[:MAX_ERRORS]
    if suffix not in CODE_SUFFIXES or not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{name}: can't be read as UTF-8 text ({type(exc).__name__})"]
    if suffix == ".py":
        try:
            compile(text, name, "exec")
        except SyntaxError as exc:
            return [f"{name}:{exc.lineno or 0}: {exc.msg}"]
        ruff = _ruff()
        if ruff:
            code, out = _run([*ruff, "check", "--no-cache", "--quiet", "--output-format=concise", f"--select={RUFF_RULES}",
                              str(path)], path.parent)
            if code not in (0, -1):
                return [line.replace(str(path), name).strip() for line in out.splitlines()
                        if line.strip() and ":" in line][:MAX_ERRORS]
        return []
    if suffix in (".js", ".mjs", ".cjs"):
        node = shutil.which("node")
        if not node:
            return []
        code, out = _run([node, "--check", str(path)], path.parent)
        if code in (0, -1):
            return []
        detail = next((line for line in out.splitlines() if "Error" in line), out.strip().splitlines()[-1] if out.strip() else "")
        at = next((line.rsplit(":", 1)[-1] for line in out.splitlines() if str(path) in line and line.rsplit(":", 1)[-1].isdigit()), "0")
        return [f"{name}:{at}: {detail.strip()[:300]}"]
    try:
        if suffix == ".json":
            json.loads(text)
        elif suffix in (".yaml", ".yml"):
            import yaml
            yaml.safe_load(text)
        elif suffix == ".toml":
            import tomllib
            tomllib.loads(text)
    except Exception as exc:  # noqa: BLE001 - every parser has its own error type
        line = getattr(exc, "lineno", None) or getattr(getattr(exc, "problem_mark", None), "line", -1) + 1
        return [f"{name}:{line or 0}: {str(exc).splitlines()[0][:300]}"]
    return []


def check(paths: list[str | Path]) -> list[str]:
    out: list[str] = []
    for p in dict.fromkeys(str(x) for x in paths):
        out += check_file(Path(p))
        if len(out) >= MAX_ERRORS:
            break
    return out[:MAX_ERRORS]


def feedback(problems: list[str]) -> str:
    return ("Your code doesn't build. Like a compiler, KBOS refuses to accept it until these are fixed:\n"
            + "\n".join(f"- {p}" for p in problems)
            + "\nRewrite each file with the fix (the whole file), then give your final answer.")
