"""The guard (M73 part 1): rules every AI tool's actions pass before they run. Standard library only.

`decide(event, ...)` reads one tool call (the hook's JSON: `tool_name`, `tool_input`, `cwd`) and returns why it must be
blocked, or None. Three rules, each a plain function so a test can plant its removal:

    secret_read      reading `.env`, keys, tokens or KBOS's secret folders (by a read tool or a shell command)
    engine_write     changing KBOS's own engine (app/src/kbos, factory/config) from a session working somewhere else
    company_leak     reaching from one company's folder into a sibling company's folder (`[guard] isolate`)

It never decides "allow": a tool call it doesn't block goes on to the AI tool's own permission rules unchanged.
`canonical` maps Codex, Gemini CLI and Cursor events onto the same names first, so every tool runs the same rules.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
from pathlib import Path, PurePath

READ_TOOLS = {"Read", "Grep", "Glob", "NotebookRead"}
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
ENGINE = ("app/src/kbos", "factory/config")
ALLOWED_SECRET_NAMES = {".env.example", ".env.sample", ".env.template"}
SECRET_NAMES = re.compile(r"^(\.env(\..+)?|id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|credentials\.json|token\.json|"
                          r"client_secret.*\.json|.*\.(pem|key|p12|pfx))$", re.I)
SECRET_DIRS = ("data/secrets", "notify-secret")
# Before the name: a separator, `<` (redirect), `,` (PowerShell lists) or `(`. After it: a separator, a wildcard, `,`,
# or trailing dots and an NTFS `:stream`, which Windows drops when it opens the file (`.env.`, `.env::$DATA` open `.env`).
SHELL_SECRET = re.compile(r"(?:^|[\s\"'/\\=<,(])(\.env(?:\.[\w.-]+)?|id_(?:rsa|ed25519|ecdsa)|[\w.-]+\.(?:pem|key|p12|pfx)|"
                          r"credentials\.json|token\.json|notify-secret)(?=\.*(?:$|:|[\s\"'|;&>),*?]))", re.I)
SHELL_WORD = re.compile(r"[^\s\"'|;&<>,()=]+")
DRIVE = re.compile(r"^[A-Za-z]:[\\/]")
GIT_BASH = re.compile(r"^/[A-Za-z](?=/|$)")                    # Git Bash on Windows: /e/clients is E:/clients
# Other AI tools' names for the same actions (checked against each tool's docs, 2026-11-11): Codex runs shell as `Bash`
# and edits as `apply_patch` (the patch text in `command`); Gemini CLI has its own names; Cursor sends one event per kind.
ALIASES = {"read_file": "Read", "read_many_files": "Read", "grep_search": "Grep", "glob": "Glob",
           "run_shell_command": "Bash", "exec_command": "Bash", "shell": "Bash",
           "write_file": "Write", "replace": "Edit", "apply_patch": "Edit"}
CURSOR_EVENTS = {"beforeShellExecution": "Bash", "beforeReadFile": "Read"}
PATCH_FILES = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$", re.M)
ESCAPE = ("If you meant to, do it yourself, or start the AI tool with KBOS_GUARD=off for this session "
          "(and turn it back on after).")


def _norm(p: str | os.PathLike) -> str:
    """One comparable form: `..` resolved (so `harbor/../northwind` is northwind), forward slashes, lower case."""
    return os.path.normpath(str(PurePath(p))).replace("\\", "/").rstrip("/").lower()


def _bare(name: str) -> str:
    """The name Windows opens: `.env.`, `.env ` and `.env::$DATA` all open `.env`."""
    return name if name in (".", "..") else name.split(":", 1)[0].rstrip(". ")


def _bare_path(p: str) -> str:
    parts = p.replace("\\", "/").split("/")
    return "/".join(s if i == 0 and DRIVE.match(s + "/") else _bare(s) for i, s in enumerate(parts))


def _harmless(name: str) -> bool:
    """`.env.example`, `.env.sample.bak`: copies meant to be shared, not secrets."""
    return name.lower() in ALLOWED_SECRET_NAMES or bool(re.search(r"\.(example|sample|template)(\.|$)", name.lower()))


def _under(path: str, folder: str) -> bool:
    p, f = _norm(path), _norm(folder)
    return p == f or p.startswith(f + "/")


def _abs(path: str, cwd: str) -> str:
    if GIT_BASH.match(path) and DRIVE.match(cwd or ""):          # a Windows session: /e/x can only mean E:/x
        path = f"{path[1].upper()}:/{path[3:]}"
    if DRIVE.match(path):
        return path
    p = Path(path)
    return str(p if p.is_absolute() else Path(cwd or ".") / p)


def _paths(tool: str, inp: dict, cwd: str) -> list[str]:
    """The file paths a read or write tool touches (Grep and Glob: their folder, a glob naming a file, and a glob's
    folder part before its first wildcard: `../harbor/**/*.md` reaches `../harbor`)."""
    out = [inp[k] for k in ("file_path", "notebook_path", "path") if isinstance(inp.get(k), str) and inp[k]]
    out += [p for p in inp.get("file_paths") or [] if isinstance(p, str) and p]
    out = [_abs(p, cwd) for p in out]
    pat = inp.get("pattern") if tool == "Glob" else inp.get("glob")
    if isinstance(pat, str) and pat:
        base = _abs(inp["path"], cwd) if isinstance(inp.get("path"), str) and inp["path"] else cwd
        parts = re.split(r"[\\/]", pat)
        if not any(ch in parts[-1] for ch in "*?["):
            out.append(_abs(pat, base))
        wild = next((i for i, s in enumerate(parts) if any(ch in s for ch in "*?[")), 0)
        if wild:
            out.append(_abs("/".join(parts[:wild]) or "/", base))
    return out


# ---------------- the three rules ----------------

def secret_read(tool: str, inp: dict, cwd: str, root: str) -> str | None:
    if tool in READ_TOOLS:
        for p in _paths(tool, inp, cwd):
            p = _bare_path(p)
            name = PurePath(p).name
            if _harmless(name):
                continue
            if SECRET_NAMES.match(name) or any(_under(p, Path(root) / d) for d in SECRET_DIRS):
                return f"{name} holds secrets (keys, tokens or passwords), so AI tools don't read it."
    if tool in SHELL_TOOLS:
        cmd = str(inp.get("command") or "")
        for m in SHELL_SECRET.finditer(cmd):
            if not _harmless(m.group(1)):
                return f"This command touches {m.group(1)}, which holds secrets, so AI tools don't run it."
        for w in SHELL_WORD.findall(cmd):          # a wildcard that matches .env (`.e?v`, `.en*`, `.*`)
            name = re.split(r"[\\/]", w)[-1]
            if name.startswith(".") and any(ch in name for ch in "*?[") and fnmatch.fnmatchcase(".env", name.lower()):
                return f"This command's {w} matches .env, which holds secrets, so AI tools don't run it."
    return None


def engine_write(tool: str, inp: dict, cwd: str, root: str) -> str | None:
    if tool not in WRITE_TOOLS or not root or _under(cwd or ".", root):
        return None                                   # working on KBOS itself: its own rules and tests apply
    for p in _paths(tool, inp, cwd):
        if any(_under(p, Path(root) / e) for e in ENGINE):
            return ("This changes KBOS's own engine from a session working on something else. KBOS's code and "
                    "settings change from a session opened in the KBOS folder, where its tests run.")
    return None


def _company(path: str, isolate: list[str]) -> tuple[str, str] | None:
    """(the isolated folder, the company folder inside it) that `path` sits in, or None."""
    for iso in isolate:
        if _under(path, iso) and _norm(path) != _norm(iso):
            rest = _norm(path)[len(_norm(iso)) + 1:]
            return _norm(iso), rest.split("/", 1)[0]
    return None


def company_leak(tool: str, inp: dict, cwd: str, root: str, isolate: list[str] | None = None) -> str | None:
    here = _company(cwd or ".", isolate or [])
    if not here:
        return None                                   # not working inside a company's folder
    if tool in READ_TOOLS | WRITE_TOOLS:
        targets = _paths(tool, inp, cwd)
    elif tool in SHELL_TOOLS:
        cmd = str(inp.get("command") or "")
        if re.search(r"\bkbos(?:\.exe)?\b.*\bowed\b.*--all\b", cmd):
            return (f"You're working in {here[1]}, and `kbos owed --all` reads every company's workspace. That view "
                    "is the owner's only: run it yourself from outside any company folder.")
        targets = [m.group(0) for m in re.finditer(r"[A-Za-z]:[\\/][^\s\"'|;&>]+|/[^\s\"'|;&>]+", cmd)]
        targets += [_abs(m.group(0), cwd) for m in                       # Git Bash: /e/clients/x is E:/clients/x
                    re.finditer(r"(?<![^\s\"'=<(,])/[A-Za-z](?:/[^\s\"'|;&>]*)?(?=$|[\s\"'|;&>),])", cmd)]
        targets += [_abs(t, cwd) for t in re.findall(r"\.\.[\\/][^\s\"'|;&>]+", cmd)]
    else:
        return None
    for t in targets:
        there = _company(t, isolate or [])
        if there and there[0] == here[0] and there[1] != here[1]:
            return (f"You're working in {here[1]}, and this reaches into {there[1]}. Companies are kept apart so "
                    "one's information never ends up in another's work.")
    return None


RULES = (secret_read, engine_write, company_leak)


def _scratch() -> list[str]:
    """Places AI tools write to on their own (temp files, their own settings and memory): never worth a question."""
    import tempfile
    return [tempfile.gettempdir(), str(Path.home() / ".claude"), str(Path.home() / ".codex")]


def outside_write(tool: str, inp: dict, cwd: str, root: str) -> str | None:
    """A warning, not a block: a write outside the folder the session is working in."""
    if tool not in WRITE_TOOLS or not cwd:
        return None
    for p in _paths(tool, inp, cwd):
        if not _under(p, cwd) and not any(_under(p, s) for s in _scratch()):
            return f"This writes {p}, outside the folder you're working in ({cwd})."
    return None


WARNINGS = (outside_write,)


def warn(event: dict, root: str = "") -> str | None:
    """Why this tool call deserves a yes from you first, or None. Only for tools that can ask (Claude Code)."""
    try:
        tool, inp, cwd = canonical(event)
        for rule in WARNINGS:
            why = rule(tool, inp, cwd, root)
            if why:
                return f"KBOS guard: {why} Allow it if you meant to."
    except Exception:  # noqa: BLE001 - the guard must never stop work by crashing
        return None
    return None


def canonical(event: dict) -> tuple[str, dict, str]:
    """(tool, input, cwd) in Claude Code's names, whichever AI tool sent the event."""
    tool = str(event.get("tool_name") or "")
    inp = event.get("tool_input") or {}
    if isinstance(inp, str):
        try:
            inp = json.loads(inp)
        except ValueError:
            inp = {}
    inp = dict(inp) if isinstance(inp, dict) else {}
    roots = event.get("workspace_roots") or []
    cwd = str(event.get("cwd") or (roots[0] if isinstance(roots, list) and roots else "") or os.getcwd())
    if not tool and event.get("hook_event_name") in CURSOR_EVENTS:          # Cursor: the fields sit at the top level
        tool = CURSOR_EVENTS[event["hook_event_name"]]
        inp = {k: event[k] for k in ("command", "file_path") if isinstance(event.get(k), str)}
    raw, tool = tool, ALIASES.get(tool, tool)
    if isinstance(inp.get("command"), list):
        inp["command"] = " ".join(map(str, inp["command"]))
    if raw == "apply_patch":
        inp = {"file_paths": [a or b for a, b in PATCH_FILES.findall(str(inp.get("command") or ""))]}
    if raw == "read_many_files":
        inp = {"file_paths": [p for p in inp.get("include") or [] if isinstance(p, str) and not any(c in p for c in "*?[")]}
    if isinstance(inp.get("dir_path"), str) and "path" not in inp:
        inp["path"] = inp["dir_path"]
    return tool, inp, cwd


def decide(event: dict, root: str = "", isolate: list[str] | None = None) -> str | None:
    """Why this tool call is blocked, or None. Never raises: a broken event blocks nothing."""
    try:
        tool, inp, cwd = canonical(event)
        for rule in RULES:
            why = rule(tool, inp, cwd, root, isolate) if rule is company_leak else rule(tool, inp, cwd, root)
            if why:
                return f"KBOS guard: {why} {ESCAPE}"
    except Exception:  # noqa: BLE001 - the guard must never stop work by crashing
        return None
    return None
