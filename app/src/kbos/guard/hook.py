"""`python -m kbos guard --for-hook [--as codex|cursor|gemini]`: the before-a-tool-runs hook. Standard library only.

Reads the tool call from stdin, asks `decide`, and prints a deny decision when a rule blocks it. Otherwise prints
nothing, so the AI tool's own permission rules decide as usual. Never fails the tool call: on any error, nothing.
`KBOS_GUARD=off` turns it off for that session; `[guard] on = false` in settings.toml turns it off for good.
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path

from . import decide, warn


def config() -> tuple[bool, str, list[str]]:
    """(on, the KBOS folder, the isolated folders), read from settings.toml without loading the settings model."""
    from ..paths import ROOT, settings_file
    path = Path(os.environ["KBOS_SETTINGS"]) if os.environ.get("KBOS_SETTINGS") else settings_file()
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    g = data.get("guard", {})
    on = bool(g.get("on", True)) and os.environ.get("KBOS_GUARD", "").lower() not in ("off", "0", "false")
    return on, str(ROOT), [str(p) for p in g.get("isolate", [])]


def deny(reason: str, tool: str = "claude") -> str:
    """The block, in the shape each AI tool reads (Claude Code and Codex share one)."""
    if tool == "gemini":
        return json.dumps({"decision": "deny", "reason": reason})
    if tool == "cursor":
        return json.dumps({"permission": "deny", "user_message": reason, "agent_message": reason})
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                              "permissionDecisionReason": reason}})


def ask(reason: str) -> str:
    """Claude Code only: ask the person first. Codex and Gemini CLI have no ask mode, so they never get a warning."""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                              "permissionDecisionReason": reason}})


def passed(tool: str = "claude") -> str:
    """What to print when nothing is blocked. Cursor treats no output as invalid (which blocks), so it gets an explicit
    pass; every other tool gets silence, so its own permission rules decide."""
    return json.dumps({"permission": "allow"}) if tool == "cursor" else ""


def main(argv: list[str] | None = None) -> int:
    argv = list(argv or [])
    tool = argv[argv.index("--as") + 1] if "--as" in argv[:-1] else "claude"
    out = passed(tool)
    try:
        on, root, isolate = config()
        if on:
            event = json.loads(sys.stdin.read() or "{}")
            why = decide(event, root, isolate)
            if why:
                out = deny(why, tool)
            elif tool == "claude" and (careful := warn(event, root)):
                out = ask(careful)
    except Exception:  # noqa: BLE001 - a guard that crashes must not block work
        out = passed(tool)
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
