"""Shell scripts (.sh, .ps1, .bat): the other scripts they run and the programs they call."""

from __future__ import annotations

import re

from . import new_facts

BUILTINS = {
    # sh / bash
    "if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while", "until", "case", "esac", "function",
    "return", "exit", "echo", "printf", "cd", "pwd", "set", "unset", "export", "local", "read", "shift", "test",
    "true", "false", "trap", "wait", "eval", "exec", "source", "declare", "readonly", "let", "break", "continue",
    "printenv", "alias", "type", "command", "builtin", "sleep", "[", "[[", "{", "}", "(", ")", "then:",
    # batch
    "@echo", "rem", "goto", "call", "start", "pushd", "popd", "setlocal", "endlocal", "title", "pause", "cls",
    "chcp", "exit", "md", "mkdir", "del", "copy", "move", "dir", "type", "ren",
    # powershell keywords
    "param", "try", "catch", "finally", "throw", "foreach", "switch", "begin", "process", "end", "elseif",
}
SCRIPT_EXT = r"\.(?:sh|bash|ps1|psm1|bat|cmd|py|js|mjs|ts)"
SCRIPT_REF = re.compile(r"""(?:^|[\s"'(=])((?:\.{1,2}[\\/]|[\w%$~{}-]+[\\/])*[\w.-]+""" + SCRIPT_EXT + r""")\b""", re.I)
FIRST = re.compile(r"^\s*(?:&\s*|\.\s+)?[\"']?([A-Za-z_][\w.+-]*)")
SPLIT = re.compile(r"\|\||&&|\||;|\$\(|`")


def _comment(line: str, lang: str) -> bool:
    s = line.strip().lower()
    return s.startswith("#") or (lang == "batch" and (s.startswith("rem ") or s.startswith("::")))


def extract_shell(rel: str, text: str, lang: str) -> dict:
    facts = new_facts()
    seen = set()
    for i, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or _comment(raw, lang):
            continue
        for m in SCRIPT_REF.finditer(raw):
            path = m.group(1).replace("\\", "/")
            if ("run", path) not in seen:
                seen.add(("run", path))
                facts["refs"].append({"kind": "run", "src": rel, "name": path, "line": i})
        for part in SPLIT.split(raw):
            m = FIRST.match(part)
            if not m:
                continue
            cmd = m.group(1).lower()
            if lang == "powershell" and re.match(r"^[a-z]+-[a-z]+$", cmd):       # Verb-Noun cmdlets: built in
                continue
            if cmd.endswith((".exe",)):
                cmd = cmd[:-4]
            if (cmd in BUILTINS or cmd.startswith(("$", "%", "-")) or "=" in part.split()[0]
                    or re.search(SCRIPT_EXT + "$", cmd) or len(cmd) < 2):
                continue
            if ("cmd", cmd) not in seen:
                seen.add(("cmd", cmd))
                facts["refs"].append({"kind": "command", "src": rel, "name": cmd, "line": i})
    return facts
