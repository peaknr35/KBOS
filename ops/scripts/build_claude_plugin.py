"""Build the KBOS Claude Code plugin for THIS install (kb-* skills, the ICM tools, MCP and hooks).

Usage: python ops/scripts/build_claude_plugin.py [--out DIR] [--hooks auto|yes|no]
Then in Claude Code: /plugin marketplace add <the printed folder>   and   /plugin install kbos@kbos
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "src"))

from kbos.connectors.claude_plugin import build  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=None, help="where to build (default ~/.kbos/claude-plugin)")
    ap.add_argument("--hooks", choices=["auto", "yes", "no"], default="auto",
                    help="auto: include the hooks unless ~/.claude/settings.json already runs them")
    a = ap.parse_args()
    r = build(a.out, hooks=a.hooks)
    print(f"Built the KBOS plugin in {r['plugin']}")
    print(f"  skills: {len(r['skills'])} ({', '.join(r['skills'])})")
    print(f"  MCP: {r['mcp']}" if r["mcp_included"] else
          "  MCP: left out (Claude Code already has a kbos server; one is enough)")
    print("  hooks: " + ("included" if r["hooks"] else "left out (already in ~/.claude/settings.json; nothing runs twice)"))
    print("Install it in Claude Code:")
    for line in r["install"]:
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
