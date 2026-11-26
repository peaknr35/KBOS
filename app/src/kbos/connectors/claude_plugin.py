"""The KBOS Claude Code plugin: one install brings the /kb-* skills, the ICM tools, the MCP server and the hooks,
all pointing at THIS KBOS install. The plugin never carries its own copy of KBOS: its MCP entry and hooks run this
install's Python, so people keep using your build and your data.

    build()  →  <dist>/.claude-plugin/marketplace.json      a local marketplace named "kbos"
                <dist>/kbos/.claude-plugin/plugin.json      the plugin
                <dist>/kbos/skills/…                        kb-* skills + icm-architect, website-icm-architect, repo-rebirth,
                                                            and the two kits wrapped as skills (discovery-to-scope,
                                                            meeting-to-package)
                <dist>/kbos/.mcp.json                       `<this python> -m kbos mcp`
                <dist>/kbos/hooks/hooks.json                session-start brief, observer, receipts (only if they aren't
                                                            already in ~/.claude/settings.json, so nothing runs twice)

Install in Claude Code: `/plugin marketplace add <dist>` then `/plugin install kbos@kbos`. The dist folder
(`~/.kbos/claude-plugin`) is built and machine-specific; rebuild after `kbos update` (the paths inside point at this install).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

from .. import __version__
from ..paths import CLAUDE_PLUGIN_DIST, KB_SKILLS_DIR, KITS_DIR
from .claude_code import CLAUDE_HOME, HOOKS, _load, hook_entry

NAME = "kbos"
SKILL_TOOLS = ("icm-architect", "website-icm-architect", "repo-rebirth")
KITS = {
    "discovery-to-scope": "Turn discovery-call notes into a process map, then a proposed scope, with a review after each "
                          "step. Use for \"scope this client\", \"I had a discovery call\", \"what should we build for "
                          "them\". Starts from notes or a transcript; it doesn't record or transcribe.",
    "meeting-to-package": "Turn meeting or workshop notes into a package people can use: a checklist, decisions and "
                          "actions, with a review before anything is final. Use for \"package this meeting\", \"turn "
                          "these notes into actions\". Starts from notes or a transcript; it doesn't record or transcribe.",
}
README = """# KBOS for Claude Code

Your own KBOS install inside Claude Code: one trusted memory for every AI tool, where every fact has a source, a date
and a trust level, and only your own word replaces a fact. This plugin brings the /kb-* skills (brain, memory, today,
board, workers, research and more), five ICM workspace tools (icm-architect, website-icm-architect, repo-rebirth,
discovery-to-scope, meeting-to-package), and, when Claude Code doesn't have them yet, the KBOS MCP server and its
session hooks. Everything runs your KBOS install; nothing in this folder is a copy of KBOS.

Skills: {skills}

Setup: KBOS must be installed and set up first (`kbos install`). Rebuild this plugin after `kbos update` or after
moving the KBOS folder: `kbos connect claude-code --plugin`.
"""
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".git")


def _kit_skill(kit: str, about: str) -> str:
    return f"""---
name: {kit}
description: {json.dumps(about)}
---

# {kit} (a KBOS kit)

This skill carries an ICM workspace in `kit/`. Each client or meeting gets its own working copy; never write into `kit/`.

1. Ask where the working copy should go (suggest a new folder named for the client or meeting). Copy `kit/` there.
2. Open the copy's `START-HERE.md` and follow it. Its `AGENTS.md` and each stage's `CONTEXT.md` say what to read and
   what to write.
3. Stop at every review point it names and show the person the output before going on. Nothing is sent to anyone.
4. If KBOS is connected (`mcp__kbos__*`), recall what KBOS already knows about this client before stage 1, and offer
   to save the approved result's decisions with `remember` (kind decision), scoped to `client:<name>`.
"""


def mcp_entry() -> dict:
    return {"mcpServers": {NAME: {"command": sys.executable, "args": ["-m", NAME, "mcp"]}}}


def kbos_mcp_registered(claude_json: Path | None = None) -> bool:
    """True when Claude Code already has a KBOS MCP server (`claude mcp add kbos …`, user scope in ~/.claude.json).
    Then the plugin leaves its own out: a second server would double all KBOS tools and start a second KBOS process."""
    try:
        servers = _load(claude_json or CLAUDE_HOME.parent / ".claude.json").get("mcpServers", {}) or {}
    except (OSError, ValueError):
        return False
    return any(name == NAME or ("kbos" in str(v.get("command", "")).lower() and "mcp" in [str(a) for a in v.get("args", [])])
               for name, v in servers.items() if isinstance(v, dict))


PLUGIN_TOOL = f"mcp__plugin_{NAME}_{NAME}__"     # what Claude Code names a plugin's own server's tools


def _allow_plugin_tools(skill_md: Path) -> None:
    """A kb-* skill lists `mcp__kbos__x`; with the plugin's own server the same tool is `mcp__plugin_kbos_kbos__x`."""
    text = skill_md.read_text(encoding="utf-8")
    def widen(m):
        names = [n.strip() for n in m.group(2).split(",") if n.strip()]
        extra = [PLUGIN_TOOL + n[len("mcp__kbos__"):] for n in names if n.startswith("mcp__kbos__")]
        return m.group(1) + ", ".join(names + [e for e in extra if e not in names])
    skill_md.write_text(re.sub(r"(?m)^(allowed-tools:\s*)(.+)$", widen, text, count=1), encoding="utf-8")


def kbos_hooks_installed(settings_path: Path | None = None) -> bool:
    """True when ~/.claude/settings.json already runs KBOS hooks (`kbos connect claude-code --hook`)."""
    try:
        hooks = _load(settings_path or CLAUDE_HOME / "settings.json").get("hooks", {})
    except (OSError, ValueError):
        return False
    return any(mark in str(h.get("command", "")) for event, mark in HOOKS.items()
               for g in hooks.get(event, []) for h in g.get("hooks", []))


def build(out: Path | None = None, hooks: str = "auto", settings_path: Path | None = None, mcp: str = "auto",
          claude_json: Path | None = None) -> dict:
    """Build the marketplace + plugin. hooks / mcp: "auto" (include unless Claude Code already has them) | "yes" | "no".
    Returns what was built, for the CLI to show."""
    out = Path(out or CLAUDE_PLUGIN_DIST)
    root = out / NAME
    if root.exists():
        shutil.rmtree(root)
    skills = root / "skills"
    skills.mkdir(parents=True)
    shipped = []
    for d in sorted(KB_SKILLS_DIR.glob("kb-*")):
        if (d / "SKILL.md").is_file():
            shutil.copytree(d, skills / d.name, ignore=IGNORE)
            shipped.append(d.name)
    for tool in SKILL_TOOLS:
        if (KITS_DIR / tool / "SKILL.md").is_file():
            shutil.copytree(KITS_DIR / tool, skills / tool, ignore=IGNORE)
            shipped.append(tool)
    for kit, about in KITS.items():
        if (KITS_DIR / kit).is_dir():
            (skills / kit).mkdir()
            shutil.copytree(KITS_DIR / kit, skills / kit / "kit", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            (skills / kit / "SKILL.md").write_text(_kit_skill(kit, about), encoding="utf-8")
            shipped.append(kit)

    with_mcp = mcp == "yes" or (mcp == "auto" and not kbos_mcp_registered(claude_json))
    if with_mcp:
        for d in skills.glob("kb-*"):
            _allow_plugin_tools(d / "SKILL.md")
    with_hooks = hooks == "yes" or (hooks == "auto" and not kbos_hooks_installed(settings_path))
    if with_hooks:
        (root / "hooks").mkdir()
        (root / "hooks" / "hooks.json").write_text(json.dumps(hook_entry(), indent=2), encoding="utf-8")
    if with_mcp:
        (root / ".mcp.json").write_text(json.dumps(mcp_entry(), indent=2), encoding="utf-8")
    (root / "README.md").write_text(README.format(skills=", ".join(shipped)), encoding="utf-8")
    (root / ".claude-plugin").mkdir()
    (root / ".claude-plugin" / "plugin.json").write_text(json.dumps({
        "name": NAME, "version": __version__,
        "description": "KBOS: one trusted memory for every AI tool. The /kb-* skills, ICM workspace tools, the KBOS MCP "
                       "server and its hooks, all running your own KBOS install.",
        "author": {"name": "KBOS"}, "license": "MIT", "keywords": ["memory", "mcp", "icm", "knowledge-base"]},
        indent=2), encoding="utf-8")
    (out / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    (out / ".claude-plugin" / "marketplace.json").write_text(json.dumps({
        "name": NAME, "owner": {"name": "KBOS"},
        "description": "Your own KBOS install as a Claude Code plugin: memory, kb-* skills and ICM tools.",
        "plugins": [{"name": NAME, "source": f"./{NAME}", "description": "Your KBOS install, inside Claude Code."}]},
        indent=2), encoding="utf-8")
    return {"dist": str(out), "plugin": str(root), "skills": shipped, "hooks": with_hooks, "mcp_included": with_mcp,
            "mcp": " ".join([sys.executable, "-m", NAME, "mcp"]),
            "install": [f"/plugin marketplace add {out}", f"/plugin install {NAME}@{NAME}"]}
