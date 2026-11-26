"""The KBOS Claude Code plugin: built for this install, carries kb-* and the ICM tools, never doubles the hooks,
and ships no real names."""

from __future__ import annotations

import json
import re
import sys

from kbos.connectors import claude_plugin
from kbos.connectors.claude_code import install_hook


def _frontmatter_name(skill_md) -> str:
    m = re.search(r"^---\s*\nname:\s*(\S+)", skill_md.read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def test_build_lays_out_a_marketplace_and_plugin(tmp_path):
    r = claude_plugin.build(tmp_path / "dist", hooks="yes", settings_path=tmp_path / "none.json",
                            claude_json=tmp_path / "none.json")
    root = tmp_path / "dist" / "kbos"
    market = json.loads((tmp_path / "dist" / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert market["name"] == "kbos" and market["plugins"][0]["source"] == "./kbos"
    plugin = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert plugin["name"] == "kbos" and plugin["version"]
    for name in ("kb-memory", "kb-brain", "icm-architect", "website-icm-architect", "repo-rebirth",
                 "discovery-to-scope", "meeting-to-package"):
        assert name in r["skills"]
        assert _frontmatter_name(root / "skills" / name / "SKILL.md") == name
    assert (root / "skills" / "kb-brain" / "rules.md").is_file()             # kb-* keep their shared rules side by side
    assert (root / "skills" / "icm-architect" / "LICENSE").is_file()         # Jake Van Clief's MIT license travels with it
    assert (root / "skills" / "discovery-to-scope" / "kit" / "START-HERE.md").is_file()
    mcp = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["kbos"]
    assert mcp["command"] == sys.executable and mcp["args"] == ["-m", "kbos", "mcp"]   # your install, not a copy
    hooks = json.loads((root / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    assert set(hooks) == {"SessionStart", "UserPromptSubmit", "Stop"}


def test_hooks_left_out_when_settings_already_run_them(tmp_path):
    settings = tmp_path / "settings.json"
    install_hook(settings)
    r = claude_plugin.build(tmp_path / "dist", hooks="auto", settings_path=settings)
    assert r["hooks"] is False and not (tmp_path / "dist" / "kbos" / "hooks").exists()
    r = claude_plugin.build(tmp_path / "dist", hooks="auto", settings_path=tmp_path / "fresh.json")
    assert r["hooks"] is True


def test_rebuild_replaces_the_old_plugin(tmp_path):
    claude_plugin.build(tmp_path / "dist", hooks="no")
    stray = tmp_path / "dist" / "kbos" / "skills" / "old-skill"
    stray.mkdir()
    claude_plugin.build(tmp_path / "dist", hooks="no")
    assert not stray.exists()


def test_no_real_names_in_the_shipped_tools(tmp_path):
    claude_plugin.build(tmp_path / "dist", hooks="no")
    words = ["nat" + "nael", "peak" + "nr35", "flow" + "forge", "trail" + "head", "nati" + " os"]   # kept apart so this file has none
    bad = re.compile("|".join(words), re.I)
    hits = [str(f) for f in (tmp_path / "dist").rglob("*") if f.is_file() and f.suffix in (".md", ".json", ".py", ".txt")
            and bad.search(f.read_text(encoding="utf-8", errors="ignore"))]
    assert hits == []


def test_mcp_left_out_when_claude_code_already_has_kbos(tmp_path):
    cj = tmp_path / ".claude.json"
    cj.write_text(json.dumps({"mcpServers": {"kbos": {"command": "kbos.exe", "args": ["mcp"]}}}), encoding="utf-8")
    r = claude_plugin.build(tmp_path / "dist", hooks="no", claude_json=cj)
    root = tmp_path / "dist" / "kbos"
    assert r["mcp_included"] is False and not (root / ".mcp.json").exists()
    assert "mcp__plugin_kbos_kbos__" not in (root / "skills" / "kb-memory" / "SKILL.md").read_text(encoding="utf-8")


def test_own_server_widens_the_kb_skills_tool_lists(tmp_path):
    r = claude_plugin.build(tmp_path / "dist", hooks="no", claude_json=tmp_path / "none.json")
    head = (tmp_path / "dist" / "kbos" / "skills" / "kb-memory" / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert r["mcp_included"] is True
    assert "mcp__kbos__remember" in head and "mcp__plugin_kbos_kbos__remember" in head
