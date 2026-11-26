"""The guard in every AI tool (M73 part 1): Codex, Gemini CLI and Cursor events are read as the same actions, each
tool gets the block in its own shape, and `kbos connect <tool> --guard` installs and removes only the guard.
Temp config folders only: never the real ~/.codex, ~/.cursor or ~/.gemini."""

from __future__ import annotations

import io
import json

import pytest

from kbos import guard
from kbos.connectors import harness as H
from kbos.connectors.claude_code import GUARD_MARK
from kbos.guard import canonical, decide, hook

ROOT = "E:/KBOS"
ISOLATE = ["E:/clients"]
SECRET = "E:/work/." + "env"            # spelled in two parts so this file's own text doesn't look like a secret path


# ---------------- every tool's event, read the same way ----------------
@pytest.mark.parametrize("event", [
    {"tool_name": "read_file", "tool_input": {"file_path": SECRET}, "cwd": "E:/work"},                    # Gemini
    {"tool_name": "run_shell_command", "tool_input": {"command": "cat ." + "env"}, "cwd": "E:/work"},       # Gemini
    {"tool_name": "Bash", "tool_input": {"command": "type ." + "env"}, "cwd": "E:/work"},                  # Codex
    {"hook_event_name": "beforeReadFile", "file_path": SECRET, "content": "x", "workspace_roots": ["E:/work"]},  # Cursor
    {"hook_event_name": "beforeShellExecution", "command": "cat ." + "env", "cwd": "E:/work"},             # Cursor
])
def test_every_tool_is_blocked_from_secrets(event):
    assert "secrets" in (decide(event, ROOT) or "")


def test_codex_patches_are_checked_file_by_file():
    patch = ("*** Begin Patch\n*** Update File: app/src/kbos/memory/store.py\n@@\n-a\n+b\n*** End Patch")
    ev = {"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": "E:/work/site"}
    assert canonical(ev)[1]["file_paths"] == ["app/src/kbos/memory/store.py"]
    ev["cwd"] = "E:/KBOS"
    assert decide(ev, ROOT) is None                                         # inside KBOS: fine
    ev["tool_input"]["command"] = patch.replace("app/src/kbos", "E:/KBOS/app/src/kbos")
    ev["cwd"] = "E:/work/site"
    assert "engine" in (decide(ev, ROOT) or "")                              # from another project: blocked


def test_gemini_folders_and_company_isolation():
    ev = {"tool_name": "grep_search", "tool_input": {"pattern": "x", "dir_path": "E:/clients/north"},
          "cwd": "E:/clients/harbor"}
    assert "north" in (decide(ev, ROOT, ISOLATE) or "")
    ev["tool_input"]["dir_path"] = "E:/clients/harbor/notes"
    assert decide(ev, ROOT, ISOLATE) is None


def test_ordinary_actions_pass_in_every_shape():
    assert decide({"tool_name": "read_file", "tool_input": {"file_path": "E:/work/a.md"}, "cwd": "E:/work"}, ROOT) is None
    assert decide({"hook_event_name": "beforeShellExecution", "command": "npm test", "cwd": "E:/work"}, ROOT) is None


# ---------------- the block, in each tool's own shape ----------------
def _run(monkeypatch, event, *argv):
    monkeypatch.setattr(hook, "config", lambda: (True, ROOT, ISOLATE))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    out = io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    assert hook.main(list(argv)) == 0
    return out.getvalue().strip()


def test_each_tool_gets_its_own_deny(monkeypatch):
    read = {"tool_name": "read_file", "tool_input": {"file_path": SECRET}, "cwd": "E:/work"}
    assert json.loads(_run(monkeypatch, read, "--for-hook", "--as", "gemini"))["decision"] == "deny"
    cur = {"hook_event_name": "beforeReadFile", "file_path": SECRET}
    assert json.loads(_run(monkeypatch, cur, "--for-hook", "--as", "cursor"))["permission"] == "deny"
    assert json.loads(_run(monkeypatch, read, "--for-hook", "--as", "codex"))["hookSpecificOutput"][
        "permissionDecision"] == "deny"


def test_cursor_always_gets_an_answer(monkeypatch):
    """Cursor treats no output as invalid, which blocks: a pass must say so, even when the guard breaks."""
    ok = {"hook_event_name": "beforeShellExecution", "command": "npm test", "cwd": "E:/work"}
    assert json.loads(_run(monkeypatch, ok, "--as", "cursor")) == {"permission": "allow"}
    monkeypatch.setattr(guard, "RULES", (lambda *a: 1 / 0,))
    assert json.loads(_run(monkeypatch, ok, "--as", "cursor")) == {"permission": "allow"}
    assert _run(monkeypatch, ok, "--as", "gemini") == ""


# ---------------- install and remove ----------------
@pytest.fixture()
def env(tmp_path):
    home, appdata = tmp_path / "home", tmp_path / "appdata"
    exe = tmp_path / "KBOS" / ".venv" / "Scripts" / "kbos.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    return home, appdata, exe


def _tool(env, name):
    return H.tools(env[0], env[1])[name]


def _commands(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    return json.dumps(data.get("hooks", {}))


@pytest.mark.parametrize("name,event", [("codex", "PreToolUse"), ("cursor", "beforeShellExecution"),
                                        ("cursor", "beforeReadFile"), ("gemini", "BeforeTool")])
def test_guard_installs_once_and_keeps_the_rest(env, name, event):
    t = _tool(env, name)
    H.apply(H.plan(t, hook=True, exe=env[2]))                              # the session brief first
    H.apply(H.plan(t, guard=True, exe=env[2]))
    H.apply(H.plan(t, guard=True, exe=env[2]))                             # twice: never doubled
    data = json.loads(t.hook_path.read_text(encoding="utf-8"))
    assert event in data["hooks"] and _commands(t.hook_path).count(GUARD_MARK) == len(H.guard_events(t))
    assert any(H.guard_present(data, t).values())
    assert any(v for v in H._present_hooks(data, t).values())               # the brief is still there


@pytest.mark.parametrize("name", ["codex", "cursor", "gemini"])
def test_guard_remove_takes_only_the_guard_and_remove_all_takes_it_too(env, name):
    t = _tool(env, name)
    H.apply(H.plan(t, hook=True, exe=env[2]))
    H.apply(H.plan(t, guard=True, exe=env[2]))
    H.apply(H.plan(t, guard=True, remove=True, exe=env[2]))
    assert GUARD_MARK not in _commands(t.hook_path) and H._present_hooks(json.loads(t.hook_path.read_text()), t)
    H.apply(H.plan(t, guard=True, exe=env[2]))
    H.apply(H.plan(t, remove=True, exe=env[2]))
    assert not t.hook_path.is_file() or GUARD_MARK not in t.hook_path.read_text(encoding="utf-8")


def test_tools_without_a_blocking_hook_get_no_guard(env):
    for name in ("windsurf", "vscode", "claude-desktop"):
        assert H.plan(_tool(env, name), guard=True, exe=env[2]) == []


def test_refresh_never_adds_the_guard(env):
    t = _tool(env, "cursor")
    H.apply(H.plan(t, hook=True, exe=env[2]))
    H.refresh_hooks(env[0], env[1])
    assert GUARD_MARK not in _commands(t.hook_path)


# ---------------- the warning before writing outside the working folder (Claude Code only) ----------------
def test_a_write_outside_the_folder_asks_first(monkeypatch):
    out = json.loads(_run(monkeypatch, {"tool_name": "Write", "tool_input": {"file_path": "E:/other/notes.md"},
                                        "cwd": "E:/work"}))
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_writes_inside_the_folder_or_to_temp_files_never_ask(monkeypatch):
    import tempfile
    assert _run(monkeypatch, {"tool_name": "Edit", "tool_input": {"file_path": "E:/work/src/a.py"}, "cwd": "E:/work"}) == ""
    tmp = tempfile.gettempdir() + "/scratch.txt"
    assert _run(monkeypatch, {"tool_name": "Write", "tool_input": {"file_path": tmp}, "cwd": "E:/work"}) == ""


def test_tools_without_an_ask_mode_never_get_a_warning(monkeypatch):
    ev = {"tool_name": "apply_patch", "tool_input": {"command": "*** Update File: E:/other/a.py\n"}, "cwd": "E:/work"}
    assert _run(monkeypatch, ev, "--as", "codex") == ""


def test_planted_without_the_warning_rule_nothing_asks(monkeypatch):
    monkeypatch.setattr(guard, "WARNINGS", ())
    assert _run(monkeypatch, {"tool_name": "Write", "tool_input": {"file_path": "E:/other/notes.md"}, "cwd": "E:/work"}) == ""
