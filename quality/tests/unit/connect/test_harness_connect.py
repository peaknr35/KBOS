"""kbos connect cursor|codex|windsurf|claude-desktop|gemini|vscode: MCP entry, hooks or rules, refresh, doctor.
Temp config folders only: never the real ~/.cursor, ~/.codex and the rest."""

from __future__ import annotations

import json
import tomllib

import pytest

from kbos.connectors import harness as H
from kbos.connectors.claude_code import HOOK_MARK


@pytest.fixture()
def env(tmp_path):
    home, appdata = tmp_path / "home", tmp_path / "appdata"
    exe = tmp_path / "KBOS" / ".venv" / "Scripts" / "kbos.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    return home, appdata, exe


def _tool(env, name):
    home, appdata, _ = env
    return H.tools(home, appdata)[name]


def _connect(env, name, **kw):
    changes = H.plan(_tool(env, name), exe=env[2], **kw)
    H.apply(changes)
    return changes


@pytest.mark.parametrize("name,key", [("cursor", "mcpServers"), ("windsurf", "mcpServers"), ("gemini", "mcpServers"),
                                      ("claude-desktop", "mcpServers"), ("vscode", "servers")])
def test_fresh_json_gets_the_entry(env, name, key):
    _connect(env, name)
    data = json.loads(_tool(env, name).mcp_path.read_text(encoding="utf-8"))
    assert data[key]["kbos"]["command"] == str(env[2]) and data[key]["kbos"]["args"] == ["mcp"]
    if name == "vscode":
        assert data[key]["kbos"]["type"] == "stdio"


def test_existing_servers_are_kept_and_a_bak_is_made(env):
    t = _tool(env, "cursor")
    t.mcp_path.parent.mkdir(parents=True)
    t.mcp_path.write_text(json.dumps({"mcpServers": {"github": {"command": "gh-mcp"}}, "other": 1}), encoding="utf-8")
    _connect(env, "cursor")
    data = json.loads(t.mcp_path.read_text(encoding="utf-8"))
    assert set(data["mcpServers"]) == {"github", "kbos"} and data["other"] == 1
    assert json.loads(t.mcp_path.with_name("mcp.json.bak").read_text(encoding="utf-8"))["mcpServers"] == {"github": {"command": "gh-mcp"}}


def test_already_connected_is_not_doubled(env):
    t = _tool(env, "cursor")
    t.mcp_path.parent.mkdir(parents=True)
    t.mcp_path.write_text(json.dumps({"mcpServers": {"kbos-old-name": {"command": str(env[2]), "args": ["mcp"]}}}), encoding="utf-8")
    _connect(env, "cursor")
    assert list(json.loads(t.mcp_path.read_text(encoding="utf-8"))["mcpServers"]) == ["kbos"]
    assert H.plan(t, exe=env[2]) == []                 # nothing left to change


def test_remove_undoes_only_kbos(env):
    t = _tool(env, "windsurf")
    t.mcp_path.parent.mkdir(parents=True)
    t.mcp_path.write_text(json.dumps({"mcpServers": {"github": {"command": "gh"}}}), encoding="utf-8")
    _connect(env, "windsurf", hook=True)
    assert H.RULES_BEGIN in t.hook_path.read_text(encoding="utf-8")
    _connect(env, "windsurf", remove=True)
    assert json.loads(t.mcp_path.read_text(encoding="utf-8")) == {"mcpServers": {"github": {"command": "gh"}}}
    assert H.RULES_BEGIN not in t.hook_path.read_text(encoding="utf-8")
    assert H.plan(t, remove=True, exe=env[2]) == []


def test_jsonc_is_refused_not_clobbered(env):
    t = _tool(env, "vscode")
    t.mcp_path.parent.mkdir(parents=True)
    t.mcp_path.write_text('{\n  // my servers\n  "servers": {}\n}', encoding="utf-8")
    with pytest.raises(ValueError, match="plain JSON"):
        H.plan(t, exe=env[2])


def test_codex_toml_round_trip(env):
    t = _tool(env, "codex")
    t.mcp_path.parent.mkdir(parents=True)
    original = '# my codex\nmodel = "gpt-5"\n\n[mcp_servers.github]\ncommand = "gh"\n'
    t.mcp_path.write_text(original, encoding="utf-8")
    _connect(env, "codex")
    text = t.mcp_path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    assert data["mcp_servers"]["kbos"] == {"command": str(env[2]), "args": ["mcp"]}
    assert data["model"] == "gpt-5" and "# my codex" in text and data["mcp_servers"]["github"]["command"] == "gh"
    _connect(env, "codex")                              # again: still one table
    assert t.mcp_path.read_text(encoding="utf-8").count("[mcp_servers.kbos]") == 1
    _connect(env, "codex", remove=True)
    assert t.mcp_path.read_text(encoding="utf-8").strip() == original.strip()


def test_codex_hooks_are_the_claude_code_three(env):
    _connect(env, "codex", hook=True)
    hooks = json.loads(_tool(env, "codex").hook_path.read_text(encoding="utf-8"))["hooks"]
    assert set(hooks) == {"SessionStart", "UserPromptSubmit", "Stop"}
    _connect(env, "codex", hook=True)
    assert len(json.loads(_tool(env, "codex").hook_path.read_text(encoding="utf-8"))["hooks"]["SessionStart"]) == 1


def test_cursor_and_gemini_hooks_ask_for_json_output(env):
    _connect(env, "cursor", hook=True)
    cur = json.loads(_tool(env, "cursor").hook_path.read_text(encoding="utf-8"))
    assert cur["version"] == 1 and cur["hooks"]["sessionStart"][0]["command"].endswith(f"{HOOK_MARK} --as cursor")
    _connect(env, "gemini", hook=True)
    gem = json.loads(_tool(env, "gemini").mcp_path.read_text(encoding="utf-8"))   # one file: MCP and hooks together
    assert "kbos" in gem["mcpServers"]
    assert gem["hooks"]["SessionStart"][0]["hooks"][0]["command"].endswith("--as gemini")
    _connect(env, "cursor", remove=True)               # an emptied hooks.json is deleted, not left as {}
    assert not _tool(env, "cursor").hook_path.exists()
    _connect(env, "gemini", hook=True, remove=True)    # shared settings.json: hooks go, the MCP entry stays
    gem = json.loads(_tool(env, "gemini").mcp_path.read_text(encoding="utf-8"))
    assert "hooks" not in gem and "kbos" in gem["mcpServers"]


def test_vscode_rules_file_is_removed_when_only_kbos_was_in_it(env):
    _connect(env, "vscode", hook=True)
    f = _tool(env, "vscode").hook_path
    assert f.read_text(encoding="utf-8").startswith(H.VSCODE_HEAD) and H.RULES in f.read_text(encoding="utf-8")
    _connect(env, "vscode", hook=True, remove=True)
    assert not f.exists() and _tool(env, "vscode").mcp_path.exists()   # --hook --remove: only the rules


def test_refresh_fixes_stale_hooks_only_where_opted_in(env):
    home, appdata, _ = env
    _connect(env, "codex", hook=True)
    t = _tool(env, "codex")
    data = json.loads(t.hook_path.read_text(encoding="utf-8"))
    data["hooks"]["SessionStart"][0]["hooks"][0]["command"] = f'"C:/old/python.exe" -m {HOOK_MARK}'
    del data["hooks"]["Stop"]
    t.hook_path.write_text(json.dumps(data), encoding="utf-8")
    _connect(env, "cursor")                            # MCP only: no hooks, so nothing is added
    changed = H.refresh_hooks(home, appdata)
    assert changed == ["codex: SessionStart, Stop"]
    hooks = json.loads(t.hook_path.read_text(encoding="utf-8"))["hooks"]
    assert hooks["SessionStart"][0]["hooks"][0]["command"] == H.hook_commands(t)["SessionStart"] and "Stop" in hooks
    assert not _tool(env, "cursor").hook_path.exists()
    assert H.refresh_hooks(home, appdata) == []


def test_refresh_updates_old_rules_text(env):
    home, appdata, _ = env
    _connect(env, "windsurf", hook=True)
    f = _tool(env, "windsurf").hook_path
    f.write_text(f"my rule\n\n{H.RULES_BEGIN}\nold text\n{H.RULES_END}\n", encoding="utf-8")
    assert H.refresh_hooks(home, appdata) == ["windsurf: rules"]
    assert "my rule" in f.read_text(encoding="utf-8") and H.RULES in f.read_text(encoding="utf-8")


def test_doctor_reports_missing_stale_and_working(env, tmp_path):
    t = _tool(env, "cursor")
    t.root.mkdir(parents=True)
    assert H.status(t, env[2])[0] == H.WARN                       # installed, not connected
    _connect(env, "cursor", hook=True)
    level, detail, _ = H.status(t, env[2])
    assert level == H.OK and "hooks current" in detail
    other = tmp_path / "elsewhere" / "kbos.exe"
    other.parent.mkdir()
    other.write_text("")
    level, detail, fix = H.status(t, other)                      # works, but it's another install
    assert level == H.WARN and "none is this install" in detail and fix
    t.mcp_path.write_text(json.dumps({"mcpServers": {"kbos": {"command": str(tmp_path / "gone.exe")}}}), encoding="utf-8")
    level, detail, fix = H.status(t, env[2])
    assert level == H.FAIL and "isn't there" in detail and fix == "kbos connect cursor --yes"


def test_installed_lists_only_tools_with_a_config_folder(env):
    home, appdata, _ = env
    (home / ".gemini").mkdir(parents=True)
    assert [t.name for t in H.installed(home, appdata)] == ["gemini"]


def test_brief_output_shapes():
    from kbos.session_brief import for_hook
    assert for_hook("x").startswith("<evidence")
    assert "additional_context" in json.loads(for_hook("x", "cursor"))
    assert json.loads(for_hook("x", "gemini"))["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert for_hook("", "cursor") == ""


def test_connect_claude_code_plugin_prints_the_install_lines(monkeypatch, capsys):
    from kbos.cli import main as cli
    from kbos.connectors import claude_plugin
    seen = {}

    def fake_build(hooks="auto", **_):
        seen["hooks"] = hooks
        return {"plugin": "D/kbos", "skills": ["kb-memory"], "hooks": False, "mcp": "py -m kbos mcp", "mcp_included": True,
                "install": ["/plugin marketplace add D", "/plugin install kbos@kbos"]}
    monkeypatch.setattr(claude_plugin, "build", fake_build)
    monkeypatch.setattr(cli, "_svc", lambda: type("S", (), {"settings": None})())
    a = cli.build_parser().parse_args(["connect", "claude-code", "--plugin", "--hooks", "auto"])
    a.fn(a)
    out = capsys.readouterr().out
    assert seen["hooks"] == "auto" and "/plugin marketplace add D" in out and "/plugin install kbos@kbos" in out
    assert "py -m kbos mcp" in out and "already in ~/.claude/settings.json" in out


def test_doctor_hints_rebuild_when_the_plugin_python_is_gone(monkeypatch, tmp_path):
    from kbos import paths
    from kbos.cli import doctor
    f = tmp_path / "kbos" / ".mcp.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"mcpServers": {"kbos": {"command": str(tmp_path / "old" / "python.exe"), "args": []}}}), encoding="utf-8")
    monkeypatch.setattr(paths, "CLAUDE_PLUGIN_DIST", tmp_path)
    r = doctor.Report(quiet=True)
    doctor._claude_plugin(r, None)
    assert r.rows[0][0] == doctor.WARN and "kbos connect claude-code --plugin" in r.rows[0][3]
